package com.sentinelmesh.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Build
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.sentinelmesh.app.data.IncidentSummary
import com.sentinelmesh.app.ui.theme.CardColor
import com.sentinelmesh.app.ui.theme.Ok
import com.sentinelmesh.app.ui.theme.Outline
import com.sentinelmesh.app.ui.theme.SevHigh
import com.sentinelmesh.app.ui.theme.SevLow
import com.sentinelmesh.app.ui.theme.SevMedium
import com.sentinelmesh.app.ui.theme.Teal
import com.sentinelmesh.app.ui.theme.TextMuted

fun severityColor(severity: String): Color = when (severity) {
    "HIGH" -> SevHigh
    "MEDIUM" -> SevMedium
    else -> SevLow
}

fun statusColor(status: String): Color = when (status) {
    "OPEN" -> SevMedium
    "INVESTIGATING" -> Teal
    "RESOLVED", "ONLINE" -> Ok
    "STALE" -> SevMedium
    "OFFLINE", "DISABLED" -> SevHigh
    else -> TextMuted
}

fun collectorColor(state: String): Color = when (state) {
    "available" -> Ok
    "error" -> SevHigh
    else -> TextMuted
}

/** One recognisable icon per rule type. */
fun ruleIcon(ruleId: String): ImageVector = when (ruleId) {
    "DEMO-001" -> Icons.Filled.PlayArrow
    "STARTUP-001" -> Icons.Filled.Build
    "LOGIN-001" -> Icons.Filled.Lock
    "DEVICE-001" -> Icons.Filled.Notifications
    "CORR-001" -> Icons.Filled.Warning
    else -> Icons.Filled.Info
}

@Composable
fun StatusDot(color: Color, size: Dp = 10.dp) {
    Box(Modifier.size(size).clip(CircleShape).background(color))
}

/** Rule icon inside a softly tinted circle. */
@Composable
fun IconBubble(icon: ImageVector, color: Color, size: Dp = 36.dp) {
    Box(
        modifier = Modifier.size(size).clip(CircleShape).background(color.copy(alpha = 0.15f)),
        contentAlignment = Alignment.Center,
    ) {
        Icon(icon, contentDescription = null, tint = color, modifier = Modifier.size(size * 0.55f))
    }
}

@Composable
fun Badge(text: String, color: Color) {
    Surface(
        color = color.copy(alpha = 0.15f),
        shape = RoundedCornerShape(6.dp),
        border = BorderStroke(1.dp, color.copy(alpha = 0.6f)),
    ) {
        Text(
            text = text,
            color = color,
            fontSize = 11.sp,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
        )
    }
}

@Composable
fun SeverityBadge(severity: String) = Badge(severity, severityColor(severity))

@Composable
fun StatusBadge(status: String) = Badge(prettyStatus(status).uppercase(), statusColor(status))

@Composable
fun SimulatedBadge() = Badge("SIMULATED", TextMuted)

@Composable
fun SectionCard(modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    Card(
        modifier = modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = CardColor),
        border = BorderStroke(1.dp, Outline),
        shape = RoundedCornerShape(14.dp),
    ) {
        Column(modifier = Modifier.padding(16.dp)) { content() }
    }
}

@Composable
fun SectionTitle(text: String) {
    Text(
        text = text,
        style = MaterialTheme.typography.titleMedium,
        fontWeight = FontWeight.SemiBold,
        modifier = Modifier.padding(bottom = 8.dp),
    )
}

@Composable
fun LoadingView() {
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        CircularProgressIndicator(color = Teal)
    }
}

@Composable
fun ErrorView(message: String, onRetry: () -> Unit) {
    Column(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        IconBubble(Icons.Filled.Warning, SevMedium, 56.dp)
        Spacer(Modifier.height(12.dp))
        Text("Something went wrong", style = MaterialTheme.typography.titleMedium)
        Spacer(Modifier.height(8.dp))
        Text(message, color = TextMuted, textAlign = TextAlign.Center)
        Spacer(Modifier.height(16.dp))
        Button(onClick = onRetry) { Text("Try again") }
    }
}

@Composable
fun EmptyView(text: String) {
    Column(
        modifier = Modifier.fillMaxWidth().padding(32.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        IconBubble(Icons.Filled.Info, Teal, 48.dp)
        Spacer(Modifier.height(10.dp))
        Text(text, color = TextMuted, textAlign = TextAlign.Center)
    }
}

/** Incident row: severity colour stripe, rule icon, badges, title and summary. */
@Composable
fun IncidentCard(incident: IncidentSummary, onClick: () -> Unit) {
    val accent = severityColor(incident.severity)
    Card(
        modifier = Modifier.fillMaxWidth().clickable(onClick = onClick),
        colors = CardDefaults.cardColors(containerColor = CardColor),
        border = BorderStroke(1.dp, Outline),
        shape = RoundedCornerShape(14.dp),
    ) {
        Row(Modifier.height(IntrinsicSize.Min)) {
            Box(Modifier.width(5.dp).fillMaxHeight().background(accent))
            Row(Modifier.padding(14.dp), verticalAlignment = Alignment.Top) {
                IconBubble(ruleIcon(incident.ruleId), accent)
                Spacer(Modifier.width(12.dp))
                Column(Modifier.weight(1f)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        SeverityBadge(incident.severity)
                        Spacer(Modifier.width(6.dp))
                        StatusBadge(incident.status)
                        if (incident.isSimulated) {
                            Spacer(Modifier.width(6.dp))
                            SimulatedBadge()
                        }
                    }
                    Spacer(Modifier.height(8.dp))
                    Text(
                        incident.title,
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(incident.summary, color = TextMuted, fontSize = 13.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
                    Spacer(Modifier.height(6.dp))
                    Text(
                        "${incident.ruleId} · ${incident.deviceName} · ${timeAgo(incident.createdAt)}",
                        color = TextMuted,
                        fontSize = 12.sp,
                    )
                }
            }
        }
    }
}

@Composable
fun LabelValue(label: String, value: String) {
    Row(Modifier.fillMaxWidth().padding(vertical = 3.dp)) {
        Text(label, color = TextMuted, fontSize = 13.sp, modifier = Modifier.width(120.dp))
        Text(value, fontSize = 13.sp, modifier = Modifier.weight(1f))
    }
}
