package eu.humle.socialpilot

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** Lagring i hukommelsen — samme kontrakt som SharedPreferences, men uden Android. */
class MemoryStore(initial: String? = null) : QueueStore {
    var value: String? = initial
    override fun read(): String? = value
    override fun write(value: String) {
        this.value = value
    }
}

class OfflineQueueTest {

    @Test
    fun handlinger_overlever_at_appen_lukkes() {
        val store = MemoryStore()
        OfflineQueue(store).enqueue(QueuedAction.Start(1, 7, 1000))

        // Ny instans oven på samme lagring svarer til et genstartet app-liv
        val genaabnet = OfflineQueue(store)

        assertEquals(listOf(QueuedAction.Start(1, 7, 1000)), genaabnet.all())
    }

    @Test
    fun start_uden_opgave_bevarer_null() {
        val queue = OfflineQueue(MemoryStore())

        queue.enqueue(QueuedAction.Start(2, null, 500))

        assertEquals(listOf(QueuedAction.Start(2, null, 500)), queue.all())
    }

    @Test
    fun raekkefoelgen_er_foerst_ind_foerst_ud() {
        val queue = OfflineQueue(MemoryStore())
        queue.enqueue(QueuedAction.Start(1, null, 100))
        queue.enqueue(QueuedAction.Stop(200))

        assertEquals(2, queue.size())
        assertEquals(QueuedAction.Start(1, null, 100), queue.all().first())

        queue.removeFirst()

        assertEquals(listOf<QueuedAction>(QueuedAction.Stop(200)), queue.all())
    }

    @Test
    fun ulaeselige_linjer_ignoreres() {
        val store = MemoryStore("skrald\nSTART|x|1|2\nSTOP|300\nSTART|4|5|400\ntomt|")

        val queue = OfflineQueue(store)

        assertEquals(listOf<QueuedAction>(QueuedAction.Stop(300), QueuedAction.Start(4, 5, 400)), queue.all())
    }

    @Test
    fun clear_toemmer_koen() {
        val store = MemoryStore()
        val queue = OfflineQueue(store)
        queue.enqueue(QueuedAction.Stop(1))

        queue.clear()

        assertTrue(queue.all().isEmpty())
        assertEquals("", store.value)
    }

    @Test
    fun tom_lagring_giver_tom_ko() {
        assertTrue(OfflineQueue(MemoryStore()).all().isEmpty())
        assertTrue(OfflineQueue(MemoryStore("")).all().isEmpty())
    }
}
