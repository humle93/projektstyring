package eu.humle.socialpilot

/** De kald, køen skal kunne afspille. ApiClient implementerer dem mod serveren. */
interface TimerSender {
    suspend fun sendStart(projectId: Int, taskId: Int?)
    suspend fun sendStop()
    suspend fun sendInterval(projectId: Int, taskId: Int?, startedAtMs: Long, stoppedAtMs: Long)
}

/**
 * Afspiller offline-køen i rækkefølge. Blev både start og stop køet, sendes de som én afsluttet
 * tidsregistrering, så varigheden bliver den, brugeren faktisk arbejdede — ikke hvornår nettet kom tilbage.
 *
 * Ved netværksfejl stopper afspilningen, og resten bliver liggende til næste forsøg. Svarer serveren
 * 4xx (fx slettet projekt eller »ingen aktiv timer«), droppes den handling, så køen ikke låser fast.
 */
class TimerSync(private val queue: OfflineQueue, private val sender: TimerSender) {

    suspend fun flush(): Int {
        var sent = 0
        while (true) {
            val pending = queue.all()
            val action = pending.firstOrNull() ?: return sent
            val following = pending.getOrNull(1)
            val interval = action is QueuedAction.Start && following is QueuedAction.Stop
            try {
                when (action) {
                    is QueuedAction.Start -> {
                        if (following is QueuedAction.Stop) {
                            sender.sendInterval(action.projectId, action.taskId, action.atMillis, following.atMillis)
                            queue.removeFirst()
                            queue.removeFirst()
                        } else {
                            sender.sendStart(action.projectId, action.taskId)
                            queue.removeFirst()
                        }
                        sent += 1
                    }
                    is QueuedAction.Stop -> {
                        sender.sendStop()
                        queue.removeFirst()
                        sent += 1
                    }
                }
            } catch (e: ApiException) {
                if (e.code == 409 && action is QueuedAction.Stop) {
                    // Der var ingen aktiv timer at stoppe — handlingen er allerede opfyldt.
                    queue.removeFirst()
                    continue
                }
                if (e.code in 400..499) {
                    queue.removeFirst()
                    if (interval) queue.removeFirst()
                    continue
                }
                return sent
            } catch (e: Exception) {
                return sent
            }
        }
    }
}
