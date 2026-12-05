package eu.humle.socialpilot

import org.junit.Assert.assertEquals
import org.junit.Test

class TimerNotificationTest {

    @Test
    fun varighed_formateres_som_timer_minutter_sekunder() {
        assertEquals("0:00:00", TimerNotification.fmtDuration(0))
        assertEquals("0:00:09", TimerNotification.fmtDuration(9))
        assertEquals("0:59:59", TimerNotification.fmtDuration(3599))
        assertEquals("1:02:05", TimerNotification.fmtDuration(3725))
        assertEquals("26:00:00", TimerNotification.fmtDuration(93600))
    }

    @Test
    fun negativ_varighed_bliver_nul() {
        assertEquals("0:00:00", TimerNotification.fmtDuration(-42))
    }

    @Test
    fun notifikationen_viser_opgaven_naar_den_findes() {
        val c = TimerNotification.content("Steamgears", "Skriv rapport", 65)

        assertEquals("Steamgears", c.title)
        assertEquals("Skriv rapport · 0:01:05", c.text)
    }

    @Test
    fun notifikationen_viser_kun_varigheden_uden_opgave() {
        assertEquals("0:01:05", TimerNotification.content("Steamgears", null, 65).text)
        assertEquals("0:01:05", TimerNotification.content("Steamgears", "   ", 65).text)
    }

    @Test
    fun tomt_projektnavn_giver_en_laesbar_titel() {
        assertEquals("Timer", TimerNotification.content("", null, 0).title)
    }

    @Test
    fun forloebet_tid_regnes_fra_starttidspunktet() {
        val started = "2026-12-03T09:00:00+00:00"
        val now = java.time.OffsetDateTime.parse("2026-12-03T09:10:30Z").toInstant().toEpochMilli()

        assertEquals(630L, TimerNotification.elapsedSeconds(started, now))
    }

    @Test
    fun urets_afvigelse_traekkes_fra() {
        val started = "2026-12-03T09:00:00+00:00"
        val now = java.time.OffsetDateTime.parse("2026-12-03T09:10:30Z").toInstant().toEpochMilli()

        // Klientens ur går 90 sekunder foran serveren
        assertEquals(540L, TimerNotification.elapsedSeconds(started, now, clockSkewMs = 90_000))
    }

    @Test
    fun tid_foer_start_eller_uforstaaelig_tid_giver_nul() {
        val started = "2026-12-03T09:00:00+00:00"
        val before = java.time.OffsetDateTime.parse("2026-12-03T08:59:00Z").toInstant().toEpochMilli()

        assertEquals(0L, TimerNotification.elapsedSeconds(started, before))
        assertEquals(0L, TimerNotification.elapsedSeconds("i morgen", before))
    }
}
