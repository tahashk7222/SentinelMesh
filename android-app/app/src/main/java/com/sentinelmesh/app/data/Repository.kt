package com.sentinelmesh.app.data

import android.content.Context
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

data class Session(val username: String, val token: String, val isAdmin: Boolean)

/**
 * Single source of truth for the session and all backend calls.
 * The login token is kept in memory only (never written to disk or logs), so it is
 * cleared when the app process ends or the user signs out. Only the backend address
 * and last username are saved.
 */
class Repository(context: Context) {

    private val prefs = context.getSharedPreferences("sentinelmesh_settings", Context.MODE_PRIVATE)
    private val api = ApiClient { backendUrl }

    private val _session = MutableStateFlow<Session?>(null)
    val session: StateFlow<Session?> = _session.asStateFlow()

    var backendUrl: String
        get() = prefs.getString(KEY_URL, DEFAULT_URL) ?: DEFAULT_URL
        set(value) = prefs.edit().putString(KEY_URL, value.trim().trimEnd('/')).apply()

    val lastUsername: String
        get() = prefs.getString(KEY_USER, "") ?: ""

    suspend fun login(username: String, password: String) {
        val result = api.login(username.trim(), password)
        prefs.edit().putString(KEY_USER, result.username).apply()
        _session.value = Session(result.username, result.accessToken, result.isAdmin)
    }

    fun logout() {
        _session.value = null
    }

    /** Runs an authenticated call; on 401 the session is cleared so the app returns to login. */
    private suspend fun <T> authed(call: suspend (String) -> T): T {
        val token = _session.value?.token ?: throw ApiException(401, "Please sign in.")
        try {
            return call(token)
        } catch (e: ApiException) {
            if (e.httpCode == 401) _session.value = null
            throw e
        }
    }

    suspend fun dashboard() = authed { api.dashboard(it) }
    suspend fun devices() = authed { api.devices(it) }
    suspend fun incidents(status: String?, severity: String?) = authed { api.incidents(it, status, severity) }
    suspend fun incident(id: String) = authed { api.incident(it, id) }
    suspend fun updateStatus(id: String, status: String, note: String) = authed { api.updateStatus(it, id, status, note) }
    suspend fun rules() = authed { api.rules(it) }

    companion object {
        const val DEFAULT_URL = "http://127.0.0.1:8000"
        private const val KEY_URL = "backend_url"
        private const val KEY_USER = "last_username"
    }
}
