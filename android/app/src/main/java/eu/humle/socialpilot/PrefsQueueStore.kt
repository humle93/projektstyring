package eu.humle.socialpilot

import android.content.SharedPreferences

/** Gemmer offline-køen i SharedPreferences, så den overlever, at appen lukkes. */
class PrefsQueueStore(private val prefs: SharedPreferences) : QueueStore {

    override fun read(): String? = prefs.getString(KEY, null)

    override fun write(value: String) {
        prefs.edit().putString(KEY, value).apply()
    }

    companion object {
        const val KEY = "offline_queue"
    }
}
