package com.sentinelmesh.app.data

import org.json.JSONArray
import org.json.JSONObject

/** Converts backend JSON into app models. Kept free of Android classes so it can be unit tested. */
object JsonParsers {

    private fun JSONObject.str(key: String): String? =
        if (!has(key) || isNull(key)) null else getString(key)

    private fun JSONObject.req(key: String): String = str(key) ?: ""

    private inline fun <T> JSONArray.mapObjects(transform: (JSONObject) -> T): List<T> =
        (0 until length()).map { transform(getJSONObject(it)) }

    private fun JSONObject.intMap(key: String): Map<String, Int> {
        val obj = optJSONObject(key) ?: return emptyMap()
        return obj.keys().asSequence().associateWith { obj.optInt(it, 0) }
    }

    private fun JSONObject.stringMap(key: String): Map<String, String> {
        val obj = optJSONObject(key) ?: return emptyMap()
        return obj.keys().asSequence().associateWith { k ->
            if (obj.isNull(k)) "null" else obj.get(k).toString()
        }
    }

    fun login(json: JSONObject) = LoginResult(
        accessToken = json.req("access_token"),
        username = json.req("username"),
        expiresAt = json.req("expires_at"),
        isAdmin = json.optBoolean("is_admin", false),
    )

    fun device(json: JSONObject) = Device(
        id = json.req("id"),
        displayName = json.req("display_name"),
        os = json.req("os"),
        status = json.req("status"),
        lastSeenAt = json.str("last_seen_at"),
        enrolledAt = json.req("enrolled_at"),
        agentVersion = json.str("agent_version"),
        collectors = json.stringMap("collectors"),
        queueDepth = json.optInt("queue_depth", 0),
        droppedEvents = json.optInt("dropped_events", 0),
    )

    fun devices(array: JSONArray): List<Device> = array.mapObjects(::device)

    fun incidentSummary(json: JSONObject) = IncidentSummary(
        id = json.req("id"),
        deviceName = json.req("device_name"),
        ruleId = json.req("rule_id"),
        title = json.req("title"),
        severity = json.req("severity"),
        status = json.req("status"),
        summary = json.req("summary"),
        isSimulated = json.optBoolean("is_simulated", false),
        evidenceCount = json.optInt("evidence_count", 0),
        createdAt = json.req("created_at"),
        updatedAt = json.req("updated_at"),
        resolvedAt = json.str("resolved_at"),
    )

    fun incidentPage(json: JSONObject) = IncidentPage(
        items = json.getJSONArray("items").mapObjects(::incidentSummary),
        total = json.optInt("total", 0),
    )

    fun incidentDetail(json: JSONObject): IncidentDetail {
        val exp = json.getJSONObject("explanation")
        val guidance = exp.getJSONArray("guidance")
        return IncidentDetail(
            summary = incidentSummary(json),
            explanation = Explanation(
                ruleName = exp.req("rule_name"),
                reason = exp.req("reason"),
                thresholdRationale = exp.req("threshold_rationale"),
                guidance = (0 until guidance.length()).map { guidance.getString(it) },
                disclaimer = exp.req("disclaimer"),
            ),
            evidence = json.getJSONArray("evidence").mapObjects {
                EvidenceEvent(
                    id = it.req("id"),
                    eventType = it.req("event_type"),
                    source = it.req("source"),
                    isTest = it.optBoolean("is_test", false),
                    observedAt = it.req("observed_at"),
                    metadata = it.stringMap("metadata"),
                )
            },
            history = json.getJSONArray("history").mapObjects {
                HistoryEntry(
                    previousStatus = it.str("previous_status"),
                    newStatus = it.req("new_status"),
                    note = it.req("note"),
                    username = it.str("username"),
                    createdAt = it.req("created_at"),
                )
            },
        )
    }

    fun dashboard(json: JSONObject) = Dashboard(
        devicesTotal = json.optInt("devices_total", 0),
        devicesOnline = json.optInt("devices_online", 0),
        devicesStale = json.optInt("devices_stale", 0),
        devicesOffline = json.optInt("devices_offline", 0),
        openIncidents = json.optInt("open_incidents", 0),
        openBySeverity = json.intMap("open_by_severity"),
        incidentsByStatus = json.intMap("incidents_by_status"),
        eventsLast24h = json.optInt("events_last_24h", 0),
        recentIncidents = json.getJSONArray("recent_incidents").mapObjects(::incidentSummary),
    )

    fun rules(array: JSONArray): List<Rule> = array.mapObjects {
        Rule(it.req("rule_id"), it.req("name"), it.req("severity"), it.req("description"))
    }

    /** Extracts a readable message from an error body like {"detail": "..."}. */
    fun errorMessage(body: String?, httpCode: Int): String {
        if (!body.isNullOrBlank()) {
            try {
                val json = JSONObject(body)
                val detail = json.opt("detail")
                if (detail is String && detail.isNotBlank()) {
                    val errors = json.optJSONArray("errors")
                    if (errors != null && errors.length() > 0) {
                        val first = errors.getJSONObject(0)
                        return "$detail ${first.optString("field")}: ${first.optString("message")}".trim()
                    }
                    return detail
                }
            } catch (ignored: Exception) {
                // fall through to the generic message
            }
        }
        return when (httpCode) {
            401 -> "Session expired or invalid credentials. Please sign in again."
            403 -> "You do not have permission for this action."
            404 -> "Not found."
            409 -> "That status change is not allowed."
            429 -> "Too many requests. Wait a moment and try again."
            in 500..599 -> "Server error ($httpCode)."
            else -> "Request failed ($httpCode)."
        }
    }
}
