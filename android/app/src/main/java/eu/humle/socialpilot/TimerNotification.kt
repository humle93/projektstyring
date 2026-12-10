package eu.humle.socialpilot

import java.time.OffsetDateTime

/** Indholdet i den vedvarende timer-notifikation. Ren Kotlin, så det kan unit-testes uden en telefon. */
data class TimerNotificationContent(val title: String, val text: String)

object TimerNotification {
    const val CHANNEL_ID = "timer"
    const val NOTIFICATION_ID = 1001

    /** "1:02:05" — timer, minutter og sekunder. */
    fun fmtDuration(seconds: Long): String {
        val s = seconds.coerceAtLeast(0)
        return "%d:%02d:%02d".format(s / 3600, s % 3600 / 60, s % 60)
    }

    /** Sekunder siden startedAt (ISO 8601 med offset), korrigeret for forskellen mellem ur og server. */
    fun elapsedSeconds(startedAt: String, nowMs: Long, clockSkewMs: Long = 0): Long {
        val started = runCatching { OffsetDateTime.parse(startedAt).toInstant().toEpochMilli() }.getOrNull()
            ?: return 0
        return ((nowMs - clockSkewMs - started) / 1000).coerceAtLeast(0)
    }

    fun content(projectName: String, taskTitle: String?, elapsedSeconds: Long): TimerNotificationContent {
        val duration = fmtDuration(elapsedSeconds)
        val text = taskTitle?.takeIf { it.isNotBlank() }?.let { "$it · $duration" } ?: duration
        return TimerNotificationContent(projectName.ifBlank { "Timer" }, text)
    }
}
