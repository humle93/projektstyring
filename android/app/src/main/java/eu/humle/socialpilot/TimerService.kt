package eu.humle.socialpilot

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.os.IBinder
import androidx.core.app.NotificationCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/**
 * Viser den kørende timer som en vedvarende notifikation, så den også ses, når appen er lukket.
 * Servicen ejer ingen tilstand: projekt, opgave og starttid følger med intenten, og servicen tæller selv.
 */
class TimerService : Service() {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private var ticker: Job? = null
    private var projectName: String = ""
    private var taskTitle: String? = null
    private var startedAt: String = ""

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val project = intent?.getStringExtra(EXTRA_PROJECT)
        if (project == null) {
            stopSelf()
            return START_NOT_STICKY
        }
        projectName = project
        taskTitle = intent.getStringExtra(EXTRA_TASK)
        startedAt = intent.getStringExtra(EXTRA_STARTED_AT).orEmpty()
        createChannel()
        startForeground(TimerNotification.NOTIFICATION_ID, build())
        ticker?.cancel()
        ticker = scope.launch {
            while (true) {
                delay(1000)
                notify(build())
            }
        }
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        ticker?.cancel()
        scope.cancel()
        super.onDestroy()
    }

    private fun build(): Notification {
        val elapsed = TimerNotification.elapsedSeconds(startedAt, System.currentTimeMillis())
        val content = TimerNotification.content(projectName, taskTitle, elapsed)
        val open = PendingIntent.getActivity(
            this, 0,
            Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        return NotificationCompat.Builder(this, TimerNotification.CHANNEL_ID)
            .setSmallIcon(android.R.drawable.ic_media_play)
            .setContentTitle(content.title)
            .setContentText(content.text)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setSilent(true)
            .setCategory(NotificationCompat.CATEGORY_STOPWATCH)
            .setContentIntent(open)
            .build()
    }

    private fun notify(notification: Notification) {
        getSystemService(NotificationManager::class.java)?.notify(TimerNotification.NOTIFICATION_ID, notification)
    }

    private fun createChannel() {
        val manager = getSystemService(NotificationManager::class.java) ?: return
        if (manager.getNotificationChannel(TimerNotification.CHANNEL_ID) != null) return
        manager.createNotificationChannel(
            NotificationChannel(TimerNotification.CHANNEL_ID, "Timer", NotificationManager.IMPORTANCE_LOW).apply {
                description = "Viser den kørende timer"
                setShowBadge(false)
            }
        )
    }

    companion object {
        const val EXTRA_PROJECT = "projekt"
        const val EXTRA_TASK = "opgave"
        const val EXTRA_STARTED_AT = "startet"

        fun start(context: Context, active: ActiveTimer) {
            val intent = Intent(context, TimerService::class.java)
                .putExtra(EXTRA_PROJECT, active.projectName)
                .putExtra(EXTRA_TASK, active.taskTitle)
                .putExtra(EXTRA_STARTED_AT, active.startedAt)
            context.startForegroundService(intent)
        }

        fun stop(context: Context) {
            context.stopService(Intent(context, TimerService::class.java))
        }
    }
}
