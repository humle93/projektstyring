"""3.3: wiring-kontrakten for Android-appen — den kæde enhedstestene ikke ser.

`TimerNotificationTest`, `OfflineQueueTest` og `TimerSyncTest` kører hver klasse
for sig. De fanger ikke, at appen holdt op med at bruge dem: fjernes
`queue.enqueue(...)` eller `TimerService.start(...)` fra `MainViewModel`, ville
alle Kotlin-testene stadig være grønne, og appen ville taste timer uden at gemme
noget offline og uden notifikation. Denne test læser de faktiske Kotlin-kilder og
manifestet og kræver, at hvert led stadig er forbundet:

  IOException  -> queue.enqueue(Start/Stop med tidspunktet)
  refresh()    -> flushQueue() -> sync.flush()
  loadAll()    -> syncTimerNotification() -> TimerService.start/stop
  logout()     -> TimerService.stop() og queue.clear() før token fjernes
  TimerService -> startForeground(startForegroundService) + notify
  ApiClient    -> TimerSender, så køen kan afspilles mod serveren

Adfærden i klasserne selv er dækket af Kotlin-testene, som `android.yml` kører.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ANDROID = ROOT / "android" / "app" / "src" / "main"
PKG = ANDROID / "java" / "eu" / "humle" / "socialpilot"


def _flat(text):
    """Kollapser linjeskift og indrykning, så kontrakten kan læses som én streng."""
    return " ".join(text.split())


def _source(name):
    return _flat((PKG / name).read_text(encoding="utf-8"))


def _manifest():
    return _flat((ANDROID / "AndroidManifest.xml").read_text(encoding="utf-8"))


def test_manifestet_deklarerer_foreground_tjenesten_og_tilladelserne():
    manifest = _manifest()

    assert 'android:name=".TimerService"' in manifest
    assert 'android:exported="false"' in manifest
    assert 'android:foregroundServiceType="specialUse"' in manifest
    for permission in ("POST_NOTIFICATIONS", "FOREGROUND_SERVICE", "FOREGROUND_SERVICE_SPECIAL_USE"):
        assert permission in manifest, permission


def test_main_view_model_koer_offline_koen_og_sender_den_igen():
    source = _source("MainViewModel.kt")

    assert "private val queue = OfflineQueue(PrefsQueueStore(prefs))" in source
    assert "private val sync = TimerSync(queue, api)" in source
    assert "catch (e: IOException)" in source
    assert "queue.enqueue( if (stopping) QueuedAction.Stop(now) " \
           "else QueuedAction.Start(projectId, taskId, now) )" in source
    assert "fun refresh() = launchSafe { flushQueue(); loadAll() }" in source
    assert "if (queue.size() > 0) runCatching { sync.flush() }" in source


def test_notifikationen_foelger_den_aktive_timer():
    source = _source("MainViewModel.kt")

    assert "syncTimerNotification(active)" in source
    assert "if (active != null) TimerService.start(getApplication(), active) " \
           "else TimerService.stop(getApplication())" in source


def test_logout_stopper_tjenesten_og_toemmer_koen_foer_token_fjernes():
    source = _source("MainViewModel.kt")
    # Kun logout-blokken: 401-vejen i launchSafe fjerner også token.
    logout = source[source.index("fun logout()"):source.index("fun refresh()")]

    stop = logout.index("TimerService.stop(getApplication())")
    clear = logout.index("queue.clear()")
    token = logout.index('prefs.edit().remove("token").apply()')
    assert stop < clear < token, "notifikation og kø skal ryddes, før tokenet forsvinder"


def test_timer_tjenesten_viser_en_vedvarende_notifikation():
    source = _source("TimerService.kt")

    assert "startForeground(TimerNotification.NOTIFICATION_ID, build())" in source
    assert "?.notify(TimerNotification.NOTIFICATION_ID, notification)" in source
    assert "createNotificationChannel" in source
    assert "context.startForegroundService(intent)" in source
    assert "context.stopService(Intent(context, TimerService::class.java))" in source


def test_api_client_kan_afspille_koen_mod_serveren():
    source = _source("ApiClient.kt")

    assert ": TimerSender" in source
    for method in ("sendStart", "sendStop", "sendInterval"):
        assert f"override suspend fun {method}(" in source, method


def test_notifikationens_kanal_og_id_er_faste():
    source = _source("TimerNotification.kt")

    assert 'const val CHANNEL_ID = "timer"' in source
    assert "const val NOTIFICATION_ID = 1001" in source
