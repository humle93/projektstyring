package eu.humle.socialpilot

/** Én timerhandling, der blev udført uden forbindelse og skal sendes senere. */
sealed class QueuedAction {
    data class Start(val projectId: Int, val taskId: Int?, val atMillis: Long) : QueuedAction()
    data class Stop(val atMillis: Long) : QueuedAction()
}

/** Lagringen af køen. Android bruger SharedPreferences; testene bruger hukommelsen. */
interface QueueStore {
    fun read(): String?
    fun write(value: String)
}

/**
 * FIFO-kø gemt som tekstlinjer: "START|projekt|opgave|millis" og "STOP|millis".
 * Linjer, der ikke kan læses, springes over — en halvskrevet eller ældre kø må ikke vælte appen.
 */
class OfflineQueue(private val store: QueueStore) {

    fun all(): List<QueuedAction> = store.read().orEmpty().lineSequence().mapNotNull(::parse).toList()

    fun size(): Int = all().size

    fun enqueue(action: QueuedAction) = save(all() + action)

    fun removeFirst() = save(all().drop(1))

    fun clear() = store.write("")

    private fun save(actions: List<QueuedAction>) {
        store.write(actions.joinToString("\n") { line(it) })
    }

    private fun line(action: QueuedAction): String = when (action) {
        is QueuedAction.Start -> "START|${action.projectId}|${action.taskId ?: ""}|${action.atMillis}"
        is QueuedAction.Stop -> "STOP|${action.atMillis}"
    }

    private fun parse(raw: String): QueuedAction? {
        val parts = raw.trim().split("|")
        return when (parts.firstOrNull()) {
            "START" -> {
                val project = parts.getOrNull(1)?.toIntOrNull()
                val at = parts.getOrNull(3)?.toLongOrNull()
                if (project == null || at == null) null
                else QueuedAction.Start(project, parts.getOrNull(2)?.toIntOrNull(), at)
            }
            "STOP" -> parts.getOrNull(1)?.toLongOrNull()?.let { QueuedAction.Stop(it) }
            else -> null
        }
    }
}
