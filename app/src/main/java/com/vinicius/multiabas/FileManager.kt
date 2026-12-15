package com.vinicius.multiabas

import android.app.Activity
import android.app.Dialog
import android.app.usage.StorageStatsManager
import android.content.Context
import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.Typeface
import android.media.MediaScannerConnection
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.os.Handler
import android.os.Looper
import android.os.StatFs
import android.os.storage.StorageManager
import android.provider.Settings
import android.text.TextUtils
import android.text.format.DateFormat
import android.text.format.Formatter
import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.webkit.MimeTypeMap
import android.widget.BaseAdapter
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ListView
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.core.content.FileProvider
import com.google.android.material.dialog.MaterialAlertDialogBuilder
import java.io.File
import java.util.Date
import java.util.PriorityQueue
import java.util.concurrent.ConcurrentHashMap

/** Gerenciador de arquivos: espaço do celular, peso das pastas, copiar, recortar, excluir, zip. */
object FileManager {

    // a área de transferência continua valendo se o gerenciador for fechado e reaberto
    private var clip: List<File> = emptyList()
    private var clipMove = false

    private val SORTS = arrayOf("Maior primeiro", "Menor primeiro", "Nome (A–Z)", "Mais recente", "Mais antigo", "Tipo")
    private val CATS = arrayOf("Vídeos", "Fotos", "Áudios", "ZIPs e compactados", "APKs", "Documentos", "Outros")

    fun open(a: Activity) {
        if (Build.VERSION.SDK_INT < 30) {
            Toast.makeText(a, "O gerenciador precisa do Android 11 ou mais novo", Toast.LENGTH_LONG).show()
            return
        }
        if (!Environment.isExternalStorageManager()) {
            MaterialAlertDialogBuilder(a)
                .setTitle("Liberar acesso aos arquivos")
                .setMessage("Para gerenciar os arquivos do celular, toque em Abrir ajustes, ative a chave, volte e abra o gerenciador de novo.")
                .setPositiveButton("Abrir ajustes") { _, _ ->
                    try {
                        a.startActivity(Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION, Uri.parse("package:" + a.packageName)))
                    } catch (_: Exception) {
                        try { a.startActivity(Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION)) } catch (_: Exception) {}
                    }
                }
                .setNegativeButton("Cancelar", null)
                .show()
            return
        }
        Screen(a).show()
    }

    private class Row(
        val file: File?, val entry: String?, val name: String, val isDir: Boolean,
        val size: Long, val known: Boolean, val time: Long, val count: Int
    ) {
        val key: String get() = file?.absolutePath ?: entry!!
    }

    private fun ext(name: String) = name.substringAfterLast('.', "").lowercase()

    private fun isZip(name: String) = ext(name) in setOf("zip", "jar", "apks", "xapk", "cbz")

    private fun category(name: String): Int = when (ext(name)) {
        "mp4", "mkv", "avi", "mov", "webm", "3gp" -> 0
        "jpg", "jpeg", "png", "gif", "webp", "heic", "bmp" -> 1
        "mp3", "m4a", "ogg", "opus", "wav", "flac", "aac" -> 2
        "zip", "rar", "7z", "tar", "gz", "xz", "apks", "xapk", "obb" -> 3
        "apk" -> 4
        "pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "md", "csv", "html", "json" -> 5
        else -> 6
    }

    private class Screen(val a: Activity) {
        val root: File = Environment.getExternalStorageDirectory()
        val prefs = a.getSharedPreferences("filemgr", 0)
        val ui = Handler(Looper.getMainLooper())

        var dir = root
        var zip: File? = null
        var zipDir = ""                       // "" ou "pasta/sub/"
        var zipEntries: List<FileOps.Entry> = emptyList()
        var biggest = false
        var sort = prefs.getInt("sort", 0).coerceIn(0, SORTS.size - 1)
        var hidden = prefs.getBoolean("hidden", false)
        val selected = LinkedHashSet<String>()
        var rows: List<Row> = emptyList()
        var maxSize = 1L
        var closed = false

        val sizes = ConcurrentHashMap<String, Long>()
        var scan: FileOps.Job? = null
        var scanning = false
        var catBytes = LongArray(CATS.size)
        var top: List<Pair<File, Long>> = emptyList()

        val cText = Ui.color(a, R.color.text)
        val cMuted = Ui.color(a, R.color.muted)
        val cAccent = Ui.color(a, R.color.accent)
        val cSurface = Ui.color(a, R.color.surface)
        val cSurface2 = Ui.color(a, R.color.surface2)
        val cDanger = Ui.color(a, R.color.danger)

        fun dp(v: Int) = Ui.dp(a, v)
        fun fmt(n: Long): String = Formatter.formatFileSize(a, n)
        fun toast(s: String) = Toast.makeText(a, s, Toast.LENGTH_LONG).show()

        fun label(t: String, size: Float, color: Int, bold: Boolean = false) = TextView(a).apply {
            text = t; textSize = size; setTextColor(color)
            if (bold) setTypeface(typeface, Typeface.BOLD)
        }

        fun button(t: String, color: Int = cText, fill: Int = cSurface2, onClick: () -> Unit) = Button(a).apply {
            isAllCaps = false; text = t; textSize = 13f; setTextColor(color)
            background = Ui.ripple(Ui.shape(a, fill, 12))
            minWidth = 0; minimumWidth = 0
            setPadding(dp(6), 0, dp(6), 0)
            setOnClickListener { onClick() }
        }

        fun bar(color: Int) = ProgressBar(a, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 1000
            progressTintList = ColorStateList.valueOf(color)
            progressBackgroundTintList = ColorStateList.valueOf(Ui.color(a, R.color.outline))
        }

        val title = label("", 18f, cText, true).apply { maxLines = 2; ellipsize = TextUtils.TruncateAt.START }
        val freeText = label("", 17f, cText, true)
        val usedText = label("", 12f, cMuted)
        val usedBar = bar(cAccent)
        val info = label("", 12f, cMuted)
        val sortBtn = button("") { chooseSort() }
        val newBtn = button("+ Pasta") { newFolder() }
        val allBtn = button("Marcar tudo") {
            if (rows.isNotEmpty() && rows.all { it.key in selected }) selected.clear() else rows.forEach { selected.add(it.key) }
            refresh()
        }
        val bottom = LinearLayout(a).apply { orientation = LinearLayout.HORIZONTAL }
        val dialog = Dialog(a, R.style.Theme_App)

        val adapter = object : BaseAdapter() {
            override fun getCount() = rows.size
            override fun getItem(i: Int) = rows[i]
            override fun getItemId(i: Int) = i.toLong()
            override fun getView(i: Int, convert: View?, parent: ViewGroup): View = rowView(rows[i])
        }
        val list = ListView(a)

        fun show() {
            val page = LinearLayout(a).apply {
                orientation = LinearLayout.VERTICAL
                setBackgroundColor(Ui.color(a, R.color.bg))
                setPadding(dp(12), dp(8), dp(12), dp(8))
                fitsSystemWindows = true
            }
            val head = LinearLayout(a).apply { gravity = Gravity.CENTER_VERTICAL }
            head.addView(button("‹", cAccent) { back() }.apply { textSize = 22f }, LinearLayout.LayoutParams(dp(46), dp(46)))
            head.addView(title, LinearLayout.LayoutParams(0, -2, 1f).apply { marginStart = dp(10); marginEnd = dp(10) })
            head.addView(button("⋮", cAccent) { menu() }.apply { textSize = 20f }, LinearLayout.LayoutParams(dp(46), dp(46)))
            page.addView(head)

            val card = LinearLayout(a).apply {
                orientation = LinearLayout.VERTICAL
                background = Ui.ripple(Ui.shape(a, cSurface, 16))
                setPadding(dp(14), dp(10), dp(14), dp(10))
                setOnClickListener { storageDetails() }
            }
            card.addView(freeText)
            card.addView(usedBar, LinearLayout.LayoutParams(-1, dp(12)))
            card.addView(usedText)
            page.addView(card, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })

            val tools = LinearLayout(a)
            tools.addView(sortBtn, LinearLayout.LayoutParams(0, dp(42), 1.5f))
            tools.addView(allBtn, LinearLayout.LayoutParams(0, dp(42), 1.1f).apply { marginStart = dp(6) })
            tools.addView(newBtn, LinearLayout.LayoutParams(0, dp(42), 0.9f).apply { marginStart = dp(6) })
            page.addView(tools, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
            page.addView(info, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(6) })

            list.adapter = adapter
            list.divider = null
            list.setOnItemClickListener { _, _, pos, _ ->
                val r = rows.getOrNull(pos) ?: return@setOnItemClickListener
                if (selected.isNotEmpty()) toggle(r) else openRow(r)
            }
            list.setOnItemLongClickListener { _, _, pos, _ -> rows.getOrNull(pos)?.let { toggle(it) }; true }
            page.addView(list, LinearLayout.LayoutParams(-1, 0, 1f))
            page.addView(bottom, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(6) })

            dialog.setContentView(page)
            dialog.window?.setLayout(-1, -1)
            dialog.setOnKeyListener { _, code, ev ->
                if (code == KeyEvent.KEYCODE_BACK) { if (ev.action == KeyEvent.ACTION_UP) back(); true } else false
            }
            dialog.setOnDismissListener { closed = true; scan?.cancel?.set(true) }
            dialog.show()
            refresh(true)
            startScan()
        }

        // ── espaço e tamanhos ──

        fun space(): Pair<Long, Long> {
            if (Build.VERSION.SDK_INT >= 26) try {
                val s = a.getSystemService(Context.STORAGE_STATS_SERVICE) as StorageStatsManager
                return s.getTotalBytes(StorageManager.UUID_DEFAULT) to s.getFreeBytes(StorageManager.UUID_DEFAULT)
            } catch (_: Exception) {}
            val st = StatFs(root.absolutePath)
            return st.totalBytes to st.availableBytes
        }

        fun updateSpace() {
            val (total, free) = space()
            val used = total - free
            freeText.text = "${fmt(free)} livres de ${fmt(total)}"
            usedBar.progress = if (total > 0) (used * 1000 / total).toInt() else 0
            usedText.text = "${fmt(used)} usados (${if (total > 0) used * 100 / total else 0}%) · toque para ver o que ocupa"
        }

        fun startScan() {
            scan?.cancel?.set(true)
            val job = FileOps.Job()
            scan = job
            scanning = true
            val tick = object : Runnable {
                override fun run() {
                    if (closed || scan !== job || !scanning) return
                    if (zip == null && !biggest) refresh()
                    ui.postDelayed(this, 1500)
                }
            }
            ui.postDelayed(tick, 700)
            Thread {
                val cats = LongArray(CATS.size)
                val heap = PriorityQueue<Pair<File, Long>>(101) { x, y -> x.second.compareTo(y.second) }
                try {
                    FileOps.sizeOf(root, sizes, job) { f, n ->
                        cats[category(f.name)] += n
                        heap.add(f to n)
                        if (heap.size > 100) heap.poll()
                    }
                } catch (_: Exception) {}
                ui.post {
                    if (closed || scan !== job) return@post
                    catBytes = cats
                    top = heap.toList().sortedByDescending { it.second }
                    scanning = false
                    refresh()
                }
            }.start()
        }

        fun storageDetails() {
            if (scanning) { toast("Ainda calculando os tamanhos, espere um instante"); return }
            val (total, free) = space()
            val seen = catBytes.sum()
            val sb = StringBuilder("Total: ${fmt(total)}\nLivre: ${fmt(free)}\nUsado: ${fmt(total - free)}\n\n")
            CATS.indices.sortedByDescending { catBytes[it] }.forEach { sb.append("${CATS[it]}: ${fmt(catBytes[it])}\n") }
            sb.append("Apps, sistema e áreas protegidas: ${fmt(maxOf(total - free - seen, 0L))}")
            sb.append("\n\nO Android não deixa nenhum app abrir os dados de outros apps; por isso essa parte aparece só como total.")
            MaterialAlertDialogBuilder(a).setTitle("O que ocupa o espaço").setMessage(sb.toString())
                .setPositiveButton("Maiores arquivos") { _, _ -> showBiggest() }
                .setNeutralButton("Apps instalados") { _, _ ->
                    try { a.startActivity(Intent(Settings.ACTION_INTERNAL_STORAGE_SETTINGS)) } catch (_: Exception) {}
                }
                .setNegativeButton("Fechar", null).show()
        }

        fun showBiggest() {
            if (scanning) { toast("Ainda calculando os tamanhos, espere um instante"); return }
            zip = null; biggest = true; selected.clear(); refresh(true)
        }

        // ── lista ──

        fun buildRows(): List<Row> {
            val z = zip
            val out: List<Row> = when {
                z != null -> {
                    val map = LinkedHashMap<String, Row>()
                    val acc = HashMap<String, Long>()
                    val num = HashMap<String, Int>()
                    for (e in zipEntries) {
                        if (!e.path.startsWith(zipDir) || e.path.length <= zipDir.length) continue
                        val rest = e.path.substring(zipDir.length)
                        val name = rest.substringBefore('/')
                        val isDir = rest.contains('/') || e.isDir
                        val key = zipDir + name
                        if (isDir) {
                            acc[key] = (acc[key] ?: 0L) + e.size
                            if (!e.isDir) num[key] = (num[key] ?: 0) + 1
                            map[key] = Row(null, key, name, true, acc[key]!!, true, e.time, num[key] ?: 0)
                        } else map[key] = Row(null, key, name, false, e.size, true, e.time, 0)
                    }
                    map.values.toList()
                }
                biggest -> top.filter { it.first.isFile }.map {
                    Row(it.first, null, it.first.name, false, it.first.length(), true, it.first.lastModified(), 0)
                }
                else -> (dir.listFiles() ?: emptyArray()).filter { hidden || !it.name.startsWith(".") }.map {
                    val d = it.isDirectory
                    val s = if (d) sizes[it.absolutePath] else it.length()
                    Row(it, null, it.name, d, s ?: 0L, s != null, it.lastModified(), if (d) it.list()?.size ?: -1 else 0)
                }
            }
            val byName = compareBy<Row, String>(String.CASE_INSENSITIVE_ORDER) { it.name }
            val dirsFirst = compareByDescending<Row> { it.isDir }
            return out.sortedWith(
                when (sort) {
                    0 -> compareByDescending<Row> { it.size }.then(byName)
                    1 -> compareBy<Row> { it.size }.then(byName)
                    2 -> dirsFirst.then(byName)
                    3 -> dirsFirst.thenByDescending { it.time }
                    4 -> dirsFirst.thenBy { it.time }
                    else -> dirsFirst.thenBy { ext(it.name) }.then(byName)
                }
            )
        }

        fun refresh(top: Boolean = false) {
            rows = buildRows()
            maxSize = maxOf(rows.maxOfOrNull { it.size } ?: 1L, 1L)
            selected.retainAll(rows.map { it.key }.toSet())
            val z = zip
            title.text = when {
                z != null -> "🗜 " + z.name + (if (zipDir.isEmpty()) "" else " / " + zipDir.trimEnd('/'))
                biggest -> "Maiores arquivos"
                dir == root -> "Armazenamento interno"
                else -> dir.absolutePath.removePrefix(root.absolutePath).trimStart('/').replace("/", " / ")
            }
            val sum = rows.sumOf { it.size }
            info.text = when {
                selected.isNotEmpty() -> "${selected.size} marcado(s) · ${fmt(rows.filter { it.key in selected }.sumOf { it.size })}"
                z == null && !biggest && dir.listFiles() == null -> "O Android não permite que apps vejam esta pasta"
                rows.isEmpty() -> "Pasta vazia"
                else -> "${rows.size} item(ns) · ${fmt(sum)}" +
                    (if (scanning && z == null) " · calculando pastas…" else " · segure para marcar")
            }
            sortBtn.text = "⇅ " + SORTS[sort]
            newBtn.isEnabled = z == null && !biggest
            newBtn.alpha = if (newBtn.isEnabled) 1f else 0.4f
            updateSpace()
            updateBottom()
            adapter.notifyDataSetChanged()
            if (top) list.setSelection(0)
        }

        fun rowView(r: Row): View {
            val line = LinearLayout(a).apply {
                gravity = Gravity.CENTER_VERTICAL
                // sem isto o botão ⋮ da linha "rouba" o toque e a lista não abre a pasta
                descendantFocusability = ViewGroup.FOCUS_BLOCK_DESCENDANTS
                setPadding(0, dp(8), 0, dp(8))
                if (r.key in selected) background = Ui.shape(a, Ui.color(a, R.color.accent_soft), 12)
            }
            line.addView(CheckBox(a).apply {
                isChecked = r.key in selected
                isFocusable = false
                setOnClickListener { toggle(r) }
            })
            val icon = when {
                r.isDir -> R.drawable.ic_folder
                isZip(r.name) -> R.drawable.ic_download
                category(r.name) == 1 -> R.drawable.ic_image
                category(r.name) == 0 || category(r.name) == 2 -> R.drawable.ic_play
                else -> R.drawable.ic_code
            }
            line.addView(ImageView(a).apply {
                setImageResource(icon); setColorFilter(if (r.isDir || isZip(r.name)) cAccent else cMuted)
            }, LinearLayout.LayoutParams(dp(26), dp(26)).apply { marginEnd = dp(10) })
            val col = LinearLayout(a).apply { orientation = LinearLayout.VERTICAL }
            col.addView(label(r.name, 15f, cText, r.isDir).apply { maxLines = 2; ellipsize = TextUtils.TruncateAt.MIDDLE })
            val parts = ArrayList<String>()
            parts.add(if (r.known) fmt(r.size) else "calculando…")
            if (r.isDir && r.count >= 0) parts.add("${r.count} item(ns)")
            if (r.time > 0) parts.add(DateFormat.getDateFormat(a).format(Date(r.time)))
            if (biggest) parts.add(r.file?.parentFile?.absolutePath?.removePrefix(root.absolutePath)?.trimStart('/') ?: "")
            col.addView(label(parts.joinToString(" · "), 12f, cMuted).apply { maxLines = 2 })
            col.addView(bar(cAccent).apply { progress = (r.size * 1000 / maxSize).toInt() }, LinearLayout.LayoutParams(-1, dp(6)))
            line.addView(col, LinearLayout.LayoutParams(0, -2, 1f))
            line.addView(button("⋮", cMuted, 0) { itemMenu(r) }.apply { textSize = 18f; isFocusable = false }, LinearLayout.LayoutParams(dp(42), dp(46)))
            return line
        }

        fun toggle(r: Row) {
            if (!selected.remove(r.key)) selected.add(r.key)
            refresh()
        }

        fun openRow(r: Row) {
            val f = r.file
            when {
                zip != null && r.isDir -> { zipDir = r.key + "/"; refresh(true) }
                zip != null -> openFromZip(r)
                f == null -> {}
                r.isDir -> { biggest = false; dir = f; refresh(true) }
                isZip(f.name) -> openZip(f)
                else -> openFile(f)
            }
        }

        fun back() {
            when {
                selected.isNotEmpty() -> { selected.clear(); refresh() }
                zip != null && zipDir.isNotEmpty() -> {
                    zipDir = zipDir.trimEnd('/').substringBeforeLast('/', "").let { if (it.isEmpty()) "" else "$it/" }
                    refresh(true)
                }
                zip != null -> { zip = null; zipEntries = emptyList(); refresh(true) }
                biggest -> { biggest = false; refresh(true) }
                dir != root -> { dir = dir.parentFile ?: root; refresh(true) }
                else -> dialog.dismiss()
            }
        }

        fun updateBottom() {
            bottom.removeAllViews()
            fun add(t: String, color: Int = cText, fill: Int = cSurface2, click: () -> Unit) {
                bottom.addView(button(t, color, fill, click), LinearLayout.LayoutParams(0, dp(48), 1f).apply { marginStart = dp(3); marginEnd = dp(3) })
            }
            val z = zip
            if (z != null) {
                if (selected.isNotEmpty()) add("Extrair marcados (${selected.size})", cText, cAccent) { extract(z, selected.toSet(), zipDir) }
                add("Extrair tudo", cText, if (selected.isEmpty()) cAccent else cSurface2) { extract(z, null, "") }
            } else if (selected.isNotEmpty()) {
                val sel = rows.filter { it.key in selected }.mapNotNull { it.file }
                add("Copiar") { toClip(sel, false) }
                add("Recortar") { toClip(sel, true) }
                add("Excluir", cDanger) { confirmDelete(sel) }
                add("Mais…") { moreMenu(sel) }
            } else if (clip.isNotEmpty() && !biggest) {
                add("Cancelar") { clip = emptyList(); refresh() }
                add((if (clipMove) "Mover para cá" else "Colar aqui") + " (${clip.size})", cText, cAccent) { paste() }
            }
        }

        // ── menus ──

        fun choose(t: String, options: List<Pair<String, () -> Unit>>) {
            MaterialAlertDialogBuilder(a).setTitle(t)
                .setItems(options.map { it.first }.toTypedArray()) { _, i -> options[i].second() }
                .show()
        }

        fun chooseSort() = choose("Organizar por", SORTS.indices.map { i ->
            SORTS[i] to { sort = i; prefs.edit().putInt("sort", i).apply(); refresh(true) }
        })

        fun menu() {
            fun go(d: File) { zip = null; biggest = false; selected.clear(); dir = d; refresh(true) }
            choose("Gerenciador", listOf(
                "Ir para o início" to { go(root) },
                "Ir para Downloads" to { go(DownloadFolders.root()) },
                "Maiores arquivos do celular" to { showBiggest() },
                "O que ocupa o espaço" to { storageDetails() },
                "Recalcular tamanhos" to { startScan(); refresh() },
                (if (hidden) "Esconder arquivos ocultos" else "Mostrar arquivos ocultos") to {
                    hidden = !hidden; prefs.edit().putBoolean("hidden", hidden).apply(); refresh()
                },
                "Fechar gerenciador" to { dialog.dismiss() }
            ))
        }

        fun itemMenu(r: Row) {
            val z = zip
            if (z != null) {
                choose(r.name, listOf(
                    "Abrir" to { openRow(r) },
                    "Extrair este" to { extract(z, setOf(r.key), zipDir) }
                ))
                return
            }
            val f = r.file ?: return
            val o = ArrayList<Pair<String, () -> Unit>>()
            o.add("Abrir" to { openRow(r) })
            if (!r.isDir && ext(f.name) == "zip") o.add("Enviar para o projeto (_incoming)" to { sendToProject(f) })
            if (!r.isDir && isZip(f.name)) o.add("Abrir com outro app" to { openFile(f) })
            if (!r.isDir && isZip(f.name)) o.add("Extrair" to { extract(f, null, "") })
            o.add("Copiar" to { toClip(listOf(f), false) })
            o.add("Recortar" to { toClip(listOf(f), true) })
            o.add("Renomear" to { rename(f) })
            o.add("Compactar em ZIP" to { compress(listOf(f)) })
            if (!r.isDir) o.add("Compartilhar" to { share(listOf(f)) })
            if (biggest) o.add("Ir até a pasta" to { biggest = false; dir = f.parentFile ?: root; refresh(true) })
            o.add("Detalhes" to { details(listOf(f)) })
            o.add("Excluir" to { confirmDelete(listOf(f)) })
            choose(r.name, o)
        }

        fun moreMenu(sel: List<File>) {
            val o = ArrayList<Pair<String, () -> Unit>>()
            if (sel.size == 1 && sel[0].isFile && ext(sel[0].name) == "zip")
                o.add("Enviar para o projeto (_incoming)" to { sendToProject(sel[0]) })
            if (sel.size == 1) o.add("Renomear" to { rename(sel[0]) })
            o.add("Compactar em ZIP" to { compress(sel) })
            if (sel.all { it.isFile && isZip(it.name) }) o.add("Extrair" to { extractMany(sel) })
            if (sel.all { it.isFile }) o.add("Compartilhar" to { share(sel) })
            o.add("Detalhes" to { details(sel) })
            choose("${sel.size} marcado(s)", o)
        }

        fun sendToProject(f: File) {
            (a as? MainActivity)?.sendZipFileToProject(f)
        }

        fun ask(t: String, initial: String, ok: (String) -> Unit) {
            val et = EditText(a).apply { setText(initial); setSingleLine(); setTextColor(cText) }
            val box = LinearLayout(a).apply { setPadding(dp(20), dp(8), dp(20), 0) }
            box.addView(et, LinearLayout.LayoutParams(-1, -2))
            MaterialAlertDialogBuilder(a).setTitle(t).setView(box)
                .setPositiveButton("OK") { _, _ ->
                    val n = et.text.toString().trim()
                    if (FileOps.validName(n)) ok(n) else toast("Nome inválido")
                }
                .setNegativeButton("Cancelar", null).show()
            et.requestFocus()
            val dot = initial.lastIndexOf('.')
            et.setSelection(0, if (dot > 0) dot else initial.length)
        }

        // ── ações ──

        fun newFolder() {
            val where = dir
            ask("Nova pasta", "Nova pasta") { n ->
                val f = File(where, n)
                if (f.exists()) toast("Já existe algo com esse nome")
                else if (!f.mkdir()) toast("Não consegui criar a pasta")
                refresh()
            }
        }

        fun rename(f: File) = ask("Renomear", f.name) { n ->
            val t = File(f.parentFile, n)
            val onlyCase = n.equals(f.name, true)
            when {
                n == f.name -> {}
                t.exists() && !onlyCase -> toast("Já existe algo com esse nome")
                !f.renameTo(t) -> toast("Não consegui renomear")
                else -> { media(listOf(f.absolutePath, t.absolutePath)); selected.clear(); startScan() }
            }
            refresh()
        }

        fun toClip(items: List<File>, move: Boolean) {
            clip = items; clipMove = move; selected.clear()
            if (biggest) { biggest = false; dir = root }
            toast("Entre na pasta de destino e toque em " + if (move) "Mover para cá" else "Colar aqui")
            refresh()
        }

        fun paste() {
            val items = clip
            val move = clipMove
            val dest = dir
            run(if (move) "Movendo" else "Copiando", { job ->
                val before = if (move) filesUnder(items) else emptyList()
                val made = FileOps.paste(items, dest, move, job)
                media(before + filesUnder(made))
            }) { ok -> if (ok && move) clip = emptyList() }
        }

        fun confirmDelete(items: List<File>) {
            if (items.isEmpty()) return
            val what = if (items.size == 1) "\"${items[0].name}\"" else "${items.size} itens"
            val folders = if (items.any { it.isDirectory }) " Pastas são apagadas com tudo que está dentro." else ""
            val chosen = rows.filter { r -> items.any { it.absolutePath == r.key } }
            val frees = if (chosen.size == items.size && chosen.all { it.known }) "Libera cerca de ${fmt(chosen.sumOf { it.size })}." else ""
            MaterialAlertDialogBuilder(a).setTitle("Excluir $what?")
                .setMessage("$frees$folders\n\nNão vai para lixeira: não dá para desfazer.")
                .setPositiveButton("Excluir") { _, _ ->
                    run("Excluindo", { job ->
                        val before = filesUnder(items)
                        try { FileOps.delete(items, job) } finally { media(before) }
                    }) { selected.clear(); clip = clip.filter { it.exists() } }
                }
                .setNegativeButton("Cancelar", null).show()
        }

        fun compress(items: List<File>) {
            val parent = items[0].parentFile ?: return
            val base = if (items.size == 1) items[0].name.let { if (items[0].isFile) it.substringBeforeLast('.') else it } else "arquivos"
            ask("Nome do ZIP", "$base.zip") { n ->
                val dest = FileOps.freeName(parent, if (n.endsWith(".zip", true)) n else "$n.zip")
                run("Compactando", { job -> FileOps.zip(items, dest, job); media(listOf(dest.absolutePath)) }) { selected.clear() }
            }
        }

        fun zipFolderFor(z: File): File {
            val parent = z.parentFile ?: root
            return FileOps.freeName(parent, z.name.substringBeforeLast('.').ifBlank { "extraido" }, true)
        }

        fun extract(z: File, only: Set<String>?, base: String) {
            val dest = zipFolderFor(z)
            run("Extraindo", { job -> FileOps.unzip(z, dest, job, only, base); media(filesUnder(listOf(dest))) }) { ok ->
                if (ok) {
                    selected.clear(); zip = null; zipEntries = emptyList(); biggest = false
                    dir = dest
                    toast("Extraído na pasta \"${dest.name}\"")
                }
            }
        }

        fun extractMany(zips: List<File>) {
            run("Extraindo", { job ->
                for (z in zips) {
                    val dest = zipFolderFor(z)
                    job.bytes.set(0)
                    FileOps.unzip(z, dest, job)
                    media(filesUnder(listOf(dest)))
                }
            }) { selected.clear() }
        }

        fun openZip(f: File) {
            toast("Abrindo ${f.name}…")
            Thread {
                val res = runCatching { FileOps.entries(f) }
                ui.post {
                    if (closed) return@post
                    res.onSuccess { zip = f; zipDir = ""; zipEntries = it; biggest = false; selected.clear(); refresh(true) }
                        .onFailure { toast("Erro: ${it.message}") }
                }
            }.start()
        }

        fun openFromZip(r: Row) {
            val z = zip ?: return
            val base = zipDir
            val cache = File(a.cacheDir, "fm_open")
            var made: File? = null
            run("Abrindo", { job ->
                cache.deleteRecursively(); cache.mkdirs()
                val d = File(cache, "z")
                FileOps.unzip(z, d, job, setOf(r.key), base)
                made = File(d, r.name)
            }, rescan = false) { ok -> if (ok) made?.let { openFile(it) } }
        }

        fun mime(f: File): String =
            if (ext(f.name) == "apk") "application/vnd.android.package-archive"
            else MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext(f.name)) ?: "*/*"

        fun uri(f: File): Uri = FileProvider.getUriForFile(a, a.packageName + ".fileprovider", f)

        fun openFile(f: File) {
            try {
                val i = Intent(Intent.ACTION_VIEW).setDataAndType(uri(f), mime(f))
                    .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                a.startActivity(if (ext(f.name) == "apk") i else Intent.createChooser(i, "Abrir com"))
            } catch (_: Exception) { toast("Nenhum app conseguiu abrir este arquivo") }
        }

        fun share(files: List<File>) {
            try {
                val uris = ArrayList<Uri>(files.map { uri(it) })
                val i = if (uris.size == 1) Intent(Intent.ACTION_SEND).setType(mime(files[0])).putExtra(Intent.EXTRA_STREAM, uris[0])
                else Intent(Intent.ACTION_SEND_MULTIPLE).setType("*/*").putParcelableArrayListExtra(Intent.EXTRA_STREAM, uris)
                i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                a.startActivity(Intent.createChooser(i, "Compartilhar"))
            } catch (_: Exception) { toast("Não consegui compartilhar") }
        }

        fun details(items: List<File>) {
            var text = ""
            run("Calculando", { job ->
                var n = 0
                var total = 0L
                items.forEach { total += FileOps.sizeOf(it, job = job) { _, _ -> n++ } }
                text = "Tamanho: ${fmt(total)}\nArquivos: $n"
                if (items.size == 1) text = "${items[0].name}\n\n$text\nModificado: " +
                    DateFormat.getMediumDateFormat(a).format(Date(items[0].lastModified())) + "\nCaminho: ${items[0].absolutePath}"
            }, rescan = false) { ok ->
                if (ok) MaterialAlertDialogBuilder(a).setTitle("Detalhes").setMessage(text).setPositiveButton("OK", null).show()
            }
        }

        fun filesUnder(items: List<File>): List<String> {
            val out = ArrayList<String>()
            fun walk(f: File) {
                if (out.size >= 3000 || FileOps.isLink(f)) return
                if (f.isDirectory) f.listFiles()?.forEach { walk(it) } else out.add(f.absolutePath)
            }
            items.forEach { walk(it) }
            return out
        }

        /** Avisa a galeria e os outros apps do que mudou. */
        fun media(paths: List<String>) {
            if (paths.isNotEmpty()) MediaScannerConnection.scanFile(a.applicationContext, paths.toTypedArray(), null, null)
        }

        /** Roda uma operação em segundo plano, com andamento e botão de cancelar. */
        fun run(what: String, work: (FileOps.Job) -> Unit, rescan: Boolean = true, done: (Boolean) -> Unit) {
            val job = FileOps.Job()
            val msg = label("Preparando…", 14f, cText).apply { maxLines = 3 }
            val pb = bar(cAccent)
            val box = LinearLayout(a).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(24), dp(8), dp(24), 0) }
            box.addView(msg)
            box.addView(pb, LinearLayout.LayoutParams(-1, dp(14)).apply { topMargin = dp(8) })
            val d = MaterialAlertDialogBuilder(a).setTitle("$what…").setView(box).setCancelable(false)
                .setNegativeButton("Cancelar") { _, _ -> job.cancel.set(true) }.create()
            d.show()
            dialog.window?.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            var running = true
            val tick = object : Runnable {
                override fun run() {
                    if (!running) return
                    val t = job.total
                    pb.isIndeterminate = t <= 0
                    if (t > 0) pb.progress = (job.bytes.get() * 1000 / t).coerceIn(0, 1000).toInt()
                    msg.text = job.current + (if (t > 0) "\n${fmt(job.bytes.get())} de ${fmt(t)}" else "")
                    ui.postDelayed(this, 300)
                }
            }
            ui.postDelayed(tick, 100)
            Thread {
                val res = runCatching { work(job) }
                ui.post {
                    running = false
                    dialog.window?.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                    try { d.dismiss() } catch (_: Exception) {}
                    if (closed) return@post
                    val e = res.exceptionOrNull()
                    if (e is FileOps.Cancelled) toast("Cancelado")
                    else if (e != null) toast("Erro: ${e.message ?: e.javaClass.simpleName}")
                    done(e == null)
                    if (rescan) startScan()
                    refresh()
                }
            }.start()
        }
    }
}
