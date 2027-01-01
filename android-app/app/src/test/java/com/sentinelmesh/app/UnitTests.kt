package com.sentinelmesh.app

import com.sentinelmesh.app.data.JsonParsers
import com.sentinelmesh.app.data.Transitions
import com.sentinelmesh.app.ui.formatTime
import com.sentinelmesh.app.ui.timeAgo
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant
import java.time.ZoneId

class UnitTests {

    @Test
    fun formatsUtcInLocalZone() {
        assertEquals("25 Dec 2026, 18:00:00", formatTime("2026-12-25T13:00:00Z", ZoneId.of("Asia/Karachi")))
        assertEquals("25 Dec 2026, 18:00:00", formatTime("2026-12-25T13:00:00.207478Z", ZoneId.of("Asia/Karachi")))
        assertEquals("-", formatTime(null))
    }

    @Test
    fun timeAgoBuckets() {
        val now = Instant.parse("2026-12-25T13:10:00Z")
        assertEquals("30s ago", timeAgo("2026-12-25T13:09:30Z", now))
        assertEquals("10 min ago", timeAgo("2026-12-25T13:00:00Z", now))
        assertEquals("never", timeAgo(null, now))
    }

    @Test
    fun transitionsMatchBackend() {
        assertEquals(listOf("INVESTIGATING", "RESOLVED"), Transitions.from("OPEN"))
        assertEquals(listOf("OPEN"), Transitions.from("RESOLVED"))
        assertTrue(Transitions.from("UNKNOWN").isEmpty())
    }

    @Test
    fun parsesIncidentDetail() {
        val json = JSONObject(
            """
            {"id":"i1","device_id":"d1","device_name":"Lab","rule_id":"DEMO-001","title":"Demo","severity":"LOW",
             "status":"OPEN","summary":"s","is_simulated":false,"evidence_count":1,
             "created_at":"2026-12-25T13:00:00Z","updated_at":"2026-12-25T13:00:00Z","resolved_at":null,
             "reason":"r",
             "explanation":{"rule_id":"DEMO-001","rule_name":"Demo","reason":"r","threshold_rationale":"t",
                            "guidance":["a","b"],"disclaimer":"not proof"},
             "evidence":[{"id":"e1","device_id":"d1","client_event_id":"c","event_type":"process_observed",
                          "source":"process_monitor","is_test":false,"observed_at":"2026-12-25T13:00:00Z",
                          "received_at":"2026-12-25T13:00:01Z","metadata":{"process_name":"notepad.exe","pid":42}}],
             "history":[{"id":"h1","previous_status":null,"new_status":"OPEN","note":"Created","username":null,
                         "created_at":"2026-12-25T13:00:00Z"}]}
            """.trimIndent()
        )
        val detail = JsonParsers.incidentDetail(json)
        assertEquals("DEMO-001", detail.summary.ruleId)
        assertNull(detail.summary.resolvedAt)
        assertEquals("notepad.exe", detail.evidence[0].metadata["process_name"])
        assertEquals("42", detail.evidence[0].metadata["pid"])
        assertEquals(listOf("a", "b"), detail.explanation.guidance)
        assertNull(detail.history[0].previousStatus)
        assertNull(detail.history[0].username)
    }

    @Test
    fun readableErrorMessages() {
        assertEquals("Invalid username or password.", JsonParsers.errorMessage("""{"detail":"Invalid username or password."}""", 401))
        assertTrue(JsonParsers.errorMessage("", 500).contains("500"))
        assertTrue(JsonParsers.errorMessage("not json", 409).contains("not allowed"))
    }
}
