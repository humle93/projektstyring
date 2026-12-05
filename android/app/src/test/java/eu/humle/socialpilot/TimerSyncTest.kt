package eu.humle.socialpilot

import java.io.IOException
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** Registrerer kaldene og kan fejle på kommando, så offline-scenariet kan testes uden netværk. */
class FakeSender : TimerSender {
    val calls = mutableListOf<String>()
    var failWith: Exception? = null

    override suspend fun sendStart(projectId: Int, taskId: Int?) {
        failWith?.let { throw it }
        calls += "start:$projectId:${taskId ?: "-"}"
    }

    override suspend fun sendStop() {
        failWith?.let { throw it }
        calls += "stop"
    }

    override suspend fun sendInterval(projectId: Int, taskId: Int?, startedAtMs: Long, stoppedAtMs: Long) {
        failWith?.let { throw it }
        calls += "interval:$projectId:${taskId ?: "-"}:$startedAtMs:$stoppedAtMs"
    }
}

class TimerSyncTest {

    @Test
    fun start_og_stop_sendes_som_en_afsluttet_registrering() = runBlocking {
        val queue = OfflineQueue(MemoryStore())
        val sender = FakeSender()
        queue.enqueue(QueuedAction.Start(1, 7, 1_000))
        queue.enqueue(QueuedAction.Stop(61_000))

        val sent = TimerSync(queue, sender).flush()

        assertEquals(1, sent)
        assertEquals(listOf("interval:1:7:1000:61000"), sender.calls)
        assertTrue(queue.all().isEmpty())
    }

    @Test
    fun enlig_start_sendes_som_start() = runBlocking {
        val queue = OfflineQueue(MemoryStore())
        val sender = FakeSender()
        queue.enqueue(QueuedAction.Start(3, null, 1_000))

        assertEquals(1, TimerSync(queue, sender).flush())
        assertEquals(listOf("start:3:-"), sender.calls)
    }

    @Test
    fun hele_koen_afspilles_i_raekkefoelge() = runBlocking {
        val queue = OfflineQueue(MemoryStore())
        val sender = FakeSender()
        queue.enqueue(QueuedAction.Start(1, null, 1_000))
        queue.enqueue(QueuedAction.Stop(2_000))
        queue.enqueue(QueuedAction.Start(2, null, 3_000))

        assertEquals(2, TimerSync(queue, sender).flush())
        assertEquals(listOf("interval:1:-:1000:2000", "start:2:-"), sender.calls)
        assertTrue(queue.all().isEmpty())
    }

    @Test
    fun netvaerksfejl_bevarer_resten_af_koen() = runBlocking {
        val queue = OfflineQueue(MemoryStore())
        val sender = FakeSender()
        queue.enqueue(QueuedAction.Start(1, null, 1_000))
        queue.enqueue(QueuedAction.Start(2, null, 2_000))
        sender.failWith = IOException("Ingen forbindelse")

        assertEquals(0, TimerSync(queue, sender).flush())
        assertEquals(2, queue.size())
        assertTrue(sender.calls.isEmpty())

        // Nettet er tilbage: hele køen sendes
        sender.failWith = null
        assertEquals(2, TimerSync(queue, sender).flush())
        assertEquals(listOf("start:1:-", "start:2:-"), sender.calls)
    }

    @Test
    fun stop_uden_aktiv_timer_droppes_uden_at_blokere_koen() = runBlocking {
        val queue = OfflineQueue(MemoryStore())
        val sender = FakeSender()
        queue.enqueue(QueuedAction.Stop(1_000))
        queue.enqueue(QueuedAction.Start(1, null, 2_000))
        sender.failWith = ApiException(409, "Ingen aktiv timer")

        val sent = TimerSync(queue, sender).flush()

        // 409 på stop er allerede opfyldt; den næste handling fejler med samme 409 og droppes også
        assertEquals(0, sent)
        assertTrue(queue.all().isEmpty())
    }

    @Test
    fun permanent_fejl_droppes_og_koen_fortsaetter() = runBlocking {
        val queue = OfflineQueue(MemoryStore())
        val sender = object : TimerSender {
            val calls = mutableListOf<String>()
            override suspend fun sendStart(projectId: Int, taskId: Int?) {
                if (projectId == 99) throw ApiException(404, "Projekt ikke fundet")
                calls += "start:$projectId"
            }
            override suspend fun sendStop() { calls += "stop" }
            override suspend fun sendInterval(projectId: Int, taskId: Int?, startedAtMs: Long, stoppedAtMs: Long) {}
        }
        queue.enqueue(QueuedAction.Start(99, null, 1_000))
        queue.enqueue(QueuedAction.Start(1, null, 2_000))

        TimerSync(queue, sender).flush()

        assertTrue(queue.all().isEmpty())
        assertEquals(listOf("start:1"), sender.calls)
    }

    @Test
    fun tom_ko_giver_nul_kald() = runBlocking {
        val sender = FakeSender()

        assertEquals(0, TimerSync(OfflineQueue(MemoryStore()), sender).flush())
        assertTrue(sender.calls.isEmpty())
    }
}
