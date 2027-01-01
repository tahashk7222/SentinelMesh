package com.sentinelmesh.app.ui

import java.time.Duration
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

private val fullFormat = DateTimeFormatter.ofPattern("dd MMM yyyy, HH:mm:ss")

/** Backend timestamps are UTC ISO 8601; show them in the phone's local time zone. */
fun formatTime(iso: String?, zone: ZoneId = ZoneId.systemDefault()): String {
    if (iso.isNullOrBlank()) return "-"
    return try {
        fullFormat.withZone(zone).format(Instant.parse(iso))
    } catch (e: Exception) {
        iso
    }
}

fun timeAgo(iso: String?, now: Instant = Instant.now()): String {
    if (iso.isNullOrBlank()) return "never"
    return try {
        val seconds = Duration.between(Instant.parse(iso), now).seconds
        when {
            seconds < 0 -> "just now"
            seconds < 60 -> "${seconds}s ago"
            seconds < 3600 -> "${seconds / 60} min ago"
            seconds < 86400 -> "${seconds / 3600} h ago"
            else -> "${seconds / 86400} d ago"
        }
    } catch (e: Exception) {
        iso
    }
}

fun prettyStatus(status: String): String = when (status) {
    "OPEN" -> "Open"
    "INVESTIGATING" -> "Investigating"
    "RESOLVED" -> "Resolved"
    "NEVER_SEEN" -> "Never seen"
    "ONLINE" -> "Online"
    "STALE" -> "Stale"
    "OFFLINE" -> "Offline"
    "DISABLED" -> "Disabled"
    else -> status
}

fun prettyEventType(type: String): String = type.replace('_', ' ').replaceFirstChar { it.uppercase() }
