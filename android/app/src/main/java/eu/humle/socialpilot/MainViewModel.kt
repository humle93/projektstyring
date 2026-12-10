package eu.humle.socialpilot

import android.app.Application
import android.content.Context
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.io.IOException
import java.time.OffsetDateTime

data class UiState(
    val loggedIn: Boolean = false,
    val needsSetup: Boolean = false,
    val serverUrl: String = "http://192.168.1.10:8000",
    val loading: Boolean = false,
    val error: String? = null,
    val projects: List<Project> = emptyList(),
    val selected: Project? = null,
    val tasks: List<Task> = emptyList(),
    val active: ActiveTimer? = null,
    val clockSkewMs: Long = 0,
    val summary: Summary? = null,
    val queued: Int = 0,
)

class MainViewModel(app: Application) : AndroidViewModel(app) {
    private val prefs = app.getSharedPreferences("socialpilot", Context.MODE_PRIVATE)
    private val api = ApiClient(prefs.getString("server", UiState().serverUrl)!!, prefs.getString("token", null))
    private val queue = OfflineQueue(PrefsQueueStore(prefs))
    private val sync = TimerSync(queue, api)

    private val _state = MutableStateFlow(UiState(serverUrl = api.baseUrl, loggedIn = api.token != null, queued = queue.size()))
    val state: StateFlow<UiState> = _state

    init { if (api.token != null) refresh() else checkSetup() }

    private fun launchSafe(block: suspend () -> Unit) = viewModelScope.launch {
        _state.update { it.copy(loading = true, error = null) }
        try { block() } catch (e: ApiException) {
            if (e.code == 401) { api.token = null; prefs.edit().remove("token").apply(); _state.update { it.copy(loggedIn = false) } }
            _state.update { it.copy(error = e.message) }
        } catch (e: Exception) {
            _state.update { it.copy(error = "Kan ikke nå serveren: ${e.message}") }
        } finally { _state.update { it.copy(loading = false) } }
    }

    fun setServer(url: String) { _state.update { it.copy(serverUrl = url) } }

    fun checkSetup() = launchSafe {
        api.baseUrl = _state.value.serverUrl
        _state.update { it.copy(needsSetup = api.needsSetup()) }
    }

    fun login(user: String, pass: String) = launchSafe {
        api.baseUrl = _state.value.serverUrl
        val token = api.login(user, pass, register = _state.value.needsSetup)
        prefs.edit().putString("server", api.baseUrl).putString("token", token).apply()
        _state.update { it.copy(loggedIn = true, needsSetup = false) }
        loadAll()
    }

    fun logout() = launchSafe {
        api.logout()
        TimerService.stop(getApplication())
        // Køen hører til den konto, der var logget ind — den må ikke sendes videre til en anden.
        queue.clear()
        prefs.edit().remove("token").apply()
        _state.update { UiState(serverUrl = it.serverUrl) }
    }

    fun refresh() = launchSafe { flushQueue(); loadAll() }

    private suspend fun loadAll() {
        val projects = api.projects()
        val (active, serverTime) = api.activeTimer()
        val selected = _state.value.selected?.let { s -> projects.find { it.id == s.id } } ?: projects.firstOrNull()
        val tasks = selected?.let { api.tasks(it.id) } ?: emptyList()
        _state.update {
            it.copy(projects = projects, selected = selected, tasks = tasks, active = active,
                clockSkewMs = skew(serverTime), summary = api.summary())
        }
        syncTimerNotification(active)
    }

    /** Sender køen, når serveren er inden for rækkevidde; ellers bliver den liggende. */
    private suspend fun flushQueue() {
        if (queue.size() > 0) runCatching { sync.flush() }
        _state.update { it.copy(queued = queue.size()) }
    }

    /** Den vedvarende notifikation følger den aktive timer — også når appen ikke er åben. */
    private fun syncTimerNotification(active: ActiveTimer?) = runCatching {
        if (active != null) TimerService.start(getApplication(), active)
        else TimerService.stop(getApplication())
    }

    fun select(p: Project) = launchSafe {
        _state.update { it.copy(selected = p, tasks = api.tasks(p.id)) }
    }

    fun addProject(name: String) = launchSafe { api.createProject(name); loadAll() }

    fun addTask(title: String) = launchSafe {
        val p = _state.value.selected ?: return@launchSafe
        api.createTask(p.id, title); loadAll()
    }

    fun advanceTask(t: Task) = launchSafe {
        val next = when (t.status) { "todo" -> "doing"; "doing" -> "done"; else -> "todo" }
        api.setTaskStatus(t.id, next); loadAll()
    }

    fun toggleTimer(projectId: Int, taskId: Int? = null) = launchSafe {
        val a = _state.value.active
        val stopping = a != null && a.projectId == projectId && taskId == null
        try {
            if (stopping) api.stopTimer()
            else {
                val (active, serverTime) = api.startTimer(projectId, taskId)
                _state.update { it.copy(active = active, clockSkewMs = skew(serverTime)) }
            }
        } catch (e: ApiException) {
            throw e
        } catch (e: IOException) {
            // Uden forbindelse: gem handlingen med det tidspunkt, den blev udført, og send den senere.
            val now = System.currentTimeMillis()
            queue.enqueue(
                if (stopping) QueuedAction.Stop(now)
                else QueuedAction.Start(projectId, taskId, now)
            )
            _state.update { it.copy(queued = queue.size(), error = "Ingen forbindelse — handlingen er gemt og sendes senere") }
            return@launchSafe
        }
        loadAll()
    }

    fun stopTimer() = launchSafe { api.stopTimer(); loadAll() }

    private fun skew(serverTime: String) = System.currentTimeMillis() - OffsetDateTime.parse(serverTime).toInstant().toEpochMilli()

    fun elapsedSeconds(a: ActiveTimer, nowMs: Long): Long =
        ((nowMs - _state.value.clockSkewMs - OffsetDateTime.parse(a.startedAt).toInstant().toEpochMilli()) / 1000).coerceAtLeast(0)

    companion object {
        fun fmt(s: Long) = "%d:%02d:%02d".format(s / 3600, s % 3600 / 60, s % 60)
        fun fmtHm(s: Long) = "%d:%02d".format(s / 3600, s % 3600 / 60)
    }
}
