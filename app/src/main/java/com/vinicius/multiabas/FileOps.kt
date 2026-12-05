package com.vinicius.multiabas

import java.io.File
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.nio.charset.Charset
import java.nio.file.Files
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicLong
import java.util.zip.ZipEntry
import java.util.zip.ZipFile
import java.util.zip.ZipOutputStream

/**
 * Operações do gerenciador de arquivos, sem nada de tela.
 * Regras: nunca sobrescreve (cria "nome (2)"), nunca segue atalhos (symlinks) e,
 * ao mover, só apaga a origem depois que a cópia terminou inteira.
 */
object FileOps {

    class Cancelled : IOException("cancelado")

    class Job {
        val cancel = AtomicBoolean(false)
        val bytes = AtomicLong(0)
        @Volatile var total = 0L
        @Volatile var current = ""
        fun check() { if (cancel.get()) throw Cancelled() }
    }

    fun isLink(f: File): Boolean = try { Files.isSymbolicLink(f.toPath()) } catch (_: Throwable) { false }

    private fun children(d: File): Array<File> =
        d.listFiles() ?: throw IOException("sem acesso à pasta ${d.name}")

    /** Tamanho total (arquivo ou pasta). Pastas sem acesso contam 0. Se [into] vier, guarda o tamanho de cada pasta. */
    fun sizeOf(f: File, into: MutableMap<String, Long>? = null, job: Job? = null, onFile: ((File, Long) -> Unit)? = null): Long {
        job?.check()
        if (isLink(f)) return 0L
        if (!f.isDirectory) {
            val n = f.length()
            onFile?.invoke(f, n)
            return n
        }
        var sum = 0L
        f.listFiles()?.forEach { sum += sizeOf(it, into, job, onFile) }
        into?.put(f.absolutePath, sum)
        return sum
    }

    /** true se [child] é a própria [parent] ou está dentro dela. */
    fun isInside(child: File, parent: File): Boolean {
        val c = child.canonicalPath
        val p = parent.canonicalPath
        return c == p || c.startsWith(p.trimEnd('/') + "/")
    }

    /** Nome livre dentro de [dir]: "foto.jpg" -> "foto (2).jpg". */
    fun freeName(dir: File, name: String, isDir: Boolean = false): File {
        var f = File(dir, name)
        if (!f.exists()) return f
        val dot = if (isDir) -1 else name.lastIndexOf('.')
        val base = if (dot > 0) name.substring(0, dot) else name
        val ext = if (dot > 0) name.substring(dot) else ""
        var i = 2
        while (f.exists()) { f = File(dir, "$base ($i)$ext"); i++ }
        return f
    }

    fun validName(n: String): Boolean =
        n.isNotBlank() && n != "." && n != ".." && n.none { it == '/' || it == '\u0000' }

    private fun requireSpace(dir: File, need: Long) {
        val free = dir.usableSpace
        if (free in 0 until need) throw IOException("não há espaço suficiente no celular")
    }

    private fun pump(input: InputStream, out: OutputStream, job: Job) {
        val buf = ByteArray(256 * 1024)
        while (true) {
            job.check()
            val n = input.read(buf)
            if (n < 0) break
            out.write(buf, 0, n)
            job.bytes.addAndGet(n.toLong())
        }
    }

    private fun copyTree(src: File, dst: File, job: Job) {
        job.check()
        if (isLink(src)) throw IOException("${src.name} é um atalho e não pode ser copiado")
        job.current = src.name
        if (src.isDirectory) {
            val kids = children(src)
            if (!dst.mkdir() && !dst.isDirectory) throw IOException("não consegui criar a pasta ${dst.name}")
            kids.forEach { copyTree(it, File(dst, it.name), job) }
        } else {
            src.inputStream().use { i -> dst.outputStream().use { o -> pump(i, o, job) } }
        }
        dst.setLastModified(src.lastModified())
    }

    /** Copia (ou move, se [move]) cada item para dentro de [dest]. Devolve o que foi criado. */
    fun paste(items: List<File>, dest: File, move: Boolean, job: Job): List<File> {
        if (!dest.isDirectory) throw IOException("a pasta de destino não existe")
        items.forEach {
            if (!it.exists()) throw IOException("${it.name} não existe mais")
            if (it.isDirectory && isInside(dest, it)) throw IOException("não dá para colar a pasta \"${it.name}\" dentro dela mesma")
        }
        val out = ArrayList<File>()
        val pending = ArrayList<File>()
        for (src in items) {
            job.check()
            if (move) {
                if (src.absoluteFile.parentFile?.canonicalPath == dest.canonicalPath) continue
                val target = freeName(dest, src.name, src.isDirectory)
                if (src.renameTo(target)) { out.add(target); continue }
            }
            pending.add(src)
        }
        job.total = pending.sumOf { sizeOf(it, job = job) }
        requireSpace(dest, job.total)
        for (src in pending) {
            val target = freeName(dest, src.name, src.isDirectory)
            try {
                copyTree(src, target, job)
            } catch (e: Throwable) {
                deleteTree(target, Job()) // remove só a cópia pela metade; a origem fica intacta
                throw e
            }
            if (move) deleteTree(src, job)
            out.add(target)
        }
        return out
    }

    private fun deleteTree(f: File, job: Job) {
        job.check()
        job.current = f.name
        if (f.isDirectory && !isLink(f)) f.listFiles()?.forEach { deleteTree(it, job) }
        if (!f.delete() && (f.exists() || isLink(f))) throw IOException("não consegui apagar ${f.name}")
    }

    fun delete(items: List<File>, job: Job) = items.forEach { if (it.exists() || isLink(it)) deleteTree(it, job) }

    /** Compacta os itens em [dest] (que não pode existir). */
    fun zip(items: List<File>, dest: File, job: Job) {
        if (dest.exists()) throw IOException("já existe ${dest.name}")
        if (items.any { it.isDirectory && isInside(dest, it) }) throw IOException("o zip não pode ficar dentro da pasta compactada")
        job.total = items.sumOf { sizeOf(it, job = job) }
        requireSpace(dest.absoluteFile.parentFile!!, job.total / 4)
        try {
            ZipOutputStream(dest.outputStream().buffered()).use { z ->
                fun add(f: File, path: String) {
                    job.check()
                    if (isLink(f)) return
                    job.current = f.name
                    if (f.isDirectory) {
                        val kids = children(f)
                        if (kids.isEmpty()) { z.putNextEntry(ZipEntry("$path/")); z.closeEntry() }
                        kids.forEach { add(it, "$path/${it.name}") }
                    } else {
                        z.putNextEntry(ZipEntry(path).also { it.time = f.lastModified() })
                        f.inputStream().use { pump(it, z, job) }
                        z.closeEntry()
                    }
                }
                items.forEach { add(it, it.name) }
            }
        } catch (e: Throwable) {
            dest.delete()
            throw e
        }
    }

    class Entry(val path: String, val isDir: Boolean, val size: Long, val packed: Long, val time: Long, val raw: String)

    private fun openZip(f: File): ZipFile = try {
        ZipFile(f).also { z -> try { z.entries().asSequence().forEach { it.name } } catch (e: Throwable) { z.close(); throw e } }
    } catch (_: Exception) {
        // zips antigos (Windows) com acentos fora do UTF-8
        try { ZipFile(f, Charset.forName("IBM437")) }
        catch (e: Exception) { throw IOException("não consegui abrir o zip (corrompido, incompleto ou formato não suportado)") }
    }

    private fun safePath(raw: String): String? {
        val parts = raw.replace('\\', '/').split('/').filter { it.isNotEmpty() && it != "." }
        if (parts.isEmpty() || parts.any { it == ".." || it.contains('\u0000') }) return null
        return parts.joinToString("/")
    }

    fun entries(zip: File): List<Entry> = openZip(zip).use { z ->
        z.entries().asSequence().mapNotNull { e ->
            val p = safePath(e.name) ?: return@mapNotNull null
            Entry(p, e.isDirectory, maxOf(e.size, 0L), maxOf(e.compressedSize, 0L), e.time, e.name)
        }.toList()
    }

    /**
     * Extrai o zip para uma pasta nova [dest]. [only] = caminhos escolhidos (arquivos ou pastas de dentro do zip);
     * null extrai tudo. [base] é o prefixo removido (a pasta de dentro do zip onde o usuário está).
     */
    fun unzip(zip: File, dest: File, job: Job, only: Set<String>? = null, base: String = ""): File {
        if (dest.exists()) throw IOException("já existe ${dest.name}")
        openZip(zip).use { z ->
            val wanted = z.entries().asSequence().mapNotNull { e ->
                val p = safePath(e.name) ?: return@mapNotNull null
                if (only != null && only.none { p == it || p.startsWith("$it/") }) null else e to p.removePrefix(base)
            }.toList()
            job.total = wanted.sumOf { maxOf(it.first.size, 0L) }
            requireSpace(dest.absoluteFile.parentFile!!, job.total)
            if (!dest.mkdirs()) throw IOException("não consegui criar a pasta ${dest.name}")
            try {
                for ((e, rel) in wanted) {
                    job.check()
                    var out = File(dest, rel)
                    if (!isInside(out, dest)) continue
                    job.current = out.name
                    if (e.isDirectory) { out.mkdirs(); continue }
                    val parent = out.parentFile!!
                    if (!parent.isDirectory && !parent.mkdirs()) throw IOException("não consegui criar a pasta ${parent.name}")
                    if (out.exists()) out = freeName(parent, out.name)
                    z.getInputStream(e).use { i -> out.outputStream().use { o -> pump(i, o, job) } }
                    if (e.time > 0) out.setLastModified(e.time)
                }
            } catch (e: Throwable) {
                deleteTree(dest, Job())
                if (e is java.util.zip.ZipException) throw IOException("zip com senha, corrompido ou em formato não suportado")
                throw e
            }
        }
        return dest
    }
}
