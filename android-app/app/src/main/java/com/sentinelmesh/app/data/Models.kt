package com.sentinelmesh.app.data

data class LoginResult(val accessToken: String, val username: String, val expiresAt: String, val isAdmin: Boolean)

data class Device(
    val id: String,
    val displayName: String,
    val os: String,
    val status: String,
    val lastSeenAt: String?,
    val enrolledAt: String,
    val agentVersion: String?,
    val collectors: Map<String, String>,
    val queueDepth: Int,
    val droppedEvents: Int,
)

data class IncidentSummary(
    val id: String,
    val deviceName: String,
    val ruleId: String,
    val title: String,
    val severity: String,
    val status: String,
    val summary: String,
    val isSimulated: Boolean,
    val evidenceCount: Int,
    val createdAt: String,
    val updatedAt: String,
    val resolvedAt: String?,
)

data class IncidentPage(val items: List<IncidentSummary>, val total: Int)

data class EvidenceEvent(
    val id: String,
    val eventType: String,
    val source: String,
    val isTest: Boolean,
    val observedAt: String,
    val metadata: Map<String, String>,
)

data class HistoryEntry(
    val previousStatus: String?,
    val newStatus: String,
    val note: String,
    val username: String?,
    val createdAt: String,
)

data class Explanation(
    val ruleName: String,
    val reason: String,
    val thresholdRationale: String,
    val guidance: List<String>,
    val disclaimer: String,
)

data class IncidentDetail(
    val summary: IncidentSummary,
    val explanation: Explanation,
    val evidence: List<EvidenceEvent>,
    val history: List<HistoryEntry>,
)

data class Dashboard(
    val devicesTotal: Int,
    val devicesOnline: Int,
    val devicesStale: Int,
    val devicesOffline: Int,
    val openIncidents: Int,
    val openBySeverity: Map<String, Int>,
    val incidentsByStatus: Map<String, Int>,
    val eventsLast24h: Int,
    val recentIncidents: List<IncidentSummary>,
)

data class Rule(val ruleId: String, val name: String, val severity: String, val description: String)

/** Status changes the backend allows, mirrored here to show only valid buttons. */
object Transitions {
    val allowed: Map<String, List<String>> = mapOf(
        "OPEN" to listOf("INVESTIGATING", "RESOLVED"),
        "INVESTIGATING" to listOf("RESOLVED", "OPEN"),
        "RESOLVED" to listOf("OPEN"),
    )

    fun from(status: String): List<String> = allowed[status] ?: emptyList()
}
