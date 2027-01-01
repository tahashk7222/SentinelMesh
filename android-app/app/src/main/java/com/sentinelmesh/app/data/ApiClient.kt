package com.sentinelmesh.app.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

class ApiException(val httpCode: Int, message: String) : Exception(message)

/**
 * Small typed REST client built on HttpURLConnection (no extra libraries).
 * The user token is sent only in the Authorization header, never in a URL.
 */
class ApiClient(private val baseUrlProvider: () -> String) {

    /**
     * Sends a request. Reads (GET) are retried once after a network failure, which
     * smooths over brief drops on slow public tunnels. Writes are never retried
     * automatically, so a status change can't be applied twice.
     */
    private suspend fun request(
        method: String,
        path: String,
        token: String?,
        body: JSONObject? = null,
    ): String {
        try {
            return send(method, path, token, body)
        } catch (e: ApiException) {
            if (e.httpCode != 0 || method != "GET" || e.message?.startsWith("Invalid") == true) throw e
        }
        delay(1_000)
        return send(method, path, token, body)
    }

    private suspend fun send(
        method: String,
        path: String,
        token: String?,
        body: JSONObject?,
    ): String = withContext(Dispatchers.IO) {
        val base = baseUrlProvider().trimEnd('/')
        val connection = try {
            URL("$base/api/v1$path").openConnection() as HttpURLConnection
        } catch (e: Exception) {
            throw ApiException(0, "Invalid backend address: $base")
        }
        try {
            connection.requestMethod = method
            // Generous timeouts: free public tunnels can add several seconds of delay.
            connection.connectTimeout = 15_000
            connection.readTimeout = 30_000
            connection.setRequestProperty("Accept", "application/json")
            // ngrok free links show a warning page to browsers; this header skips it for the app.
            connection.setRequestProperty("ngrok-skip-browser-warning", "1")
            if (token != null) connection.setRequestProperty("Authorization", "Bearer $token")
            if (body != null) {
                connection.doOutput = true
                connection.setRequestProperty("Content-Type", "application/json")
                connection.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            }
            val code = connection.responseCode
            val stream = if (code in 200..299) connection.inputStream else connection.errorStream
            // Reading the body to the end and closing it lets Android reuse the same
            // connection (and its HTTPS handshake) for the next request: much faster
            // over a tunnel than opening a new connection every time.
            val text = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: ""
            if (code !in 200..299) throw ApiException(code, JsonParsers.errorMessage(text, code))
            text
        } catch (e: IOException) {
            connection.disconnect()
            throw ApiException(
                0,
                "Cannot reach the backend at $base. Check the address, and that the backend " +
                    "(and the tunnel or USB connection) is running."
            )
        }
    }

    private fun enc(value: String) = URLEncoder.encode(value, "UTF-8")

    suspend fun login(username: String, password: String): LoginResult {
        val body = JSONObject().put("username", username).put("password", password)
        return JsonParsers.login(JSONObject(request("POST", "/auth/login", null, body)))
    }

    suspend fun dashboard(token: String): Dashboard =
        JsonParsers.dashboard(JSONObject(request("GET", "/dashboard", token)))

    suspend fun devices(token: String): List<Device> =
        JsonParsers.devices(JSONArray(request("GET", "/devices", token)))

    suspend fun incidents(token: String, status: String?, severity: String?, limit: Int = 50): IncidentPage {
        val params = buildList {
            add("limit=$limit")
            if (status != null) add("status=${enc(status)}")
            if (severity != null) add("severity=${enc(severity)}")
        }.joinToString("&")
        return JsonParsers.incidentPage(JSONObject(request("GET", "/incidents?$params", token)))
    }

    suspend fun incident(token: String, id: String): IncidentDetail =
        JsonParsers.incidentDetail(JSONObject(request("GET", "/incidents/${enc(id)}", token)))

    suspend fun updateStatus(token: String, id: String, status: String, note: String): IncidentDetail {
        val body = JSONObject().put("status", status).put("note", note)
        // POST (not PATCH): some Android versions' HttpURLConnection refuse PATCH.
        return JsonParsers.incidentDetail(JSONObject(request("POST", "/incidents/${enc(id)}/status", token, body)))
    }

    suspend fun rules(token: String): List<Rule> =
        JsonParsers.rules(JSONArray(request("GET", "/rules", token)))
}
