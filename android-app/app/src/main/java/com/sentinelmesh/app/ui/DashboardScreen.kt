package com.sentinelmesh.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Warning
import androidx.compose.ui.Alignment
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.sentinelmesh.app.data.Dashboard
import com.sentinelmesh.app.data.Repository
import com.sentinelmesh.app.ui.theme.CardColor
import com.sentinelmesh.app.ui.theme.Ok
import com.sentinelmesh.app.ui.theme.Outline
import com.sentinelmesh.app.ui.theme.SevHigh
import com.sentinelmesh.app.ui.theme.SevLow
import com.sentinelmesh.app.ui.theme.SevMedium
import com.sentinelmesh.app.ui.theme.Teal
import com.sentinelmesh.app.ui.theme.TextMuted

@Composable
fun DashboardScreen(repository: Repository, onOpenIncident: (String) -> Unit) {
    val vm: DashboardViewModel = viewModel(factory = factoryOf { DashboardViewModel(repository) })
    val state by vm.state.collectAsState()
    val refreshing by vm.refreshing.collectAsState()
    PollWhileVisible { vm.refresh() }

    Column(Modifier.fillMaxSize()) {
        ScreenHeader("Dashboard", refreshing = refreshing, onRefresh = vm::refresh)
        when (val s = state) {
            is UiState.Loading -> LoadingView()
            is UiState.Error -> ErrorView(s.message, vm::refresh)
            is UiState.Success -> DashboardContent(s.data, onOpenIncident)
        }
    }
}

@Composable
private fun DashboardContent(d: Dashboard, onOpenIncident: (String) -> Unit) {
    LazyColumn(
        contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item { StatusBanner(d) }
        item {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                StatTile("Open incidents", d.openIncidents.toString(), Teal, Modifier.weight(1f))
                StatTile(
                    "Devices online",
                    "${d.devicesOnline}/${d.devicesTotal}",
                    if (d.devicesTotal > 0 && d.devicesOnline == d.devicesTotal) Ok else SevMedium,
                    Modifier.weight(1f),
                )
            }
        }
        item {
            SectionCard {
                SectionTitle("Open incidents by severity")
                SeverityBar(
                    high = d.openBySeverity["HIGH"] ?: 0,
                    medium = d.openBySeverity["MEDIUM"] ?: 0,
                    low = d.openBySeverity["LOW"] ?: 0,
                )
            }
        }
        item {
            SectionCard {
                SectionTitle("Overview")
                LabelValue("Stale devices", d.devicesStale.toString())
                LabelValue("Offline devices", d.devicesOffline.toString())
                LabelValue("Investigating", (d.incidentsByStatus["INVESTIGATING"] ?: 0).toString())
                LabelValue("Resolved", (d.incidentsByStatus["RESOLVED"] ?: 0).toString())
                LabelValue("Events (24 h)", d.eventsLast24h.toString())
                Spacer(Modifier.height(4.dp))
                Text("Severity counts include open and investigating incidents.", color = TextMuted, fontSize = 12.sp)
            }
        }
        item { SectionTitle("Recent incidents") }
        if (d.recentIncidents.isEmpty()) {
            item { EmptyView("No incidents yet. Start the agent and open Notepad to see the demo rule fire.") }
        } else {
            items(d.recentIncidents, key = { it.id }) { incident ->
                IncidentCard(incident) { onOpenIncident(incident.id) }
            }
        }
    }
}

/** Large "All clear" / "N need attention" card at the top of the dashboard. */
@Composable
private fun StatusBanner(d: Dashboard) {
    val high = d.openBySeverity["HIGH"] ?: 0
    val medium = d.openBySeverity["MEDIUM"] ?: 0
    val clear = d.openIncidents == 0
    val color = when {
        clear -> Ok
        high > 0 -> SevHigh
        medium > 0 -> SevMedium
        else -> SevLow
    }
    val title = if (clear) "All clear" else "${d.openIncidents} incident${if (d.openIncidents == 1) "" else "s"} need attention"
    val subtitle = if (clear) {
        "No open incidents · ${d.devicesOnline}/${d.devicesTotal} devices online"
    } else {
        "${if (high > 0) "$high high · " else ""}${d.devicesOnline}/${d.devicesTotal} devices online · tap an incident below"
    }
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = CardColor),
        border = BorderStroke(1.dp, color.copy(alpha = 0.5f)),
        shape = RoundedCornerShape(16.dp),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .background(Brush.horizontalGradient(listOf(color.copy(alpha = 0.22f), Color.Transparent)))
                .padding(18.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            IconBubble(if (clear) Icons.Filled.CheckCircle else Icons.Filled.Warning, color, 52.dp)
            Spacer(Modifier.width(14.dp))
            Column(Modifier.weight(1f)) {
                Text(title, fontSize = 20.sp, fontWeight = FontWeight.Bold, color = color)
                Spacer(Modifier.height(2.dp))
                Text(subtitle, color = TextMuted, fontSize = 13.sp)
            }
        }
    }
}

/** Proportional HIGH / MEDIUM / LOW bar with a legend (labels, not colour alone). */
@Composable
private fun SeverityBar(high: Int, medium: Int, low: Int) {
    val total = high + medium + low
    Row(
        modifier = Modifier.fillMaxWidth().height(12.dp).clip(RoundedCornerShape(6.dp)).background(Outline),
    ) {
        if (total > 0) {
            if (high > 0) Box(Modifier.weight(high.toFloat()).fillMaxHeight().background(SevHigh))
            if (medium > 0) Box(Modifier.weight(medium.toFloat()).fillMaxHeight().background(SevMedium))
            if (low > 0) Box(Modifier.weight(low.toFloat()).fillMaxHeight().background(SevLow))
        }
    }
    Spacer(Modifier.height(10.dp))
    Row(horizontalArrangement = Arrangement.spacedBy(16.dp), verticalAlignment = Alignment.CenterVertically) {
        LegendItem("High", high, SevHigh)
        LegendItem("Medium", medium, SevMedium)
        LegendItem("Low", low, SevLow)
    }
}

@Composable
private fun LegendItem(label: String, count: Int, color: Color) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        StatusDot(color)
        Spacer(Modifier.width(6.dp))
        Text("$label $count", fontSize = 13.sp)
    }
}

@Composable
private fun StatTile(label: String, value: String, accent: Color, modifier: Modifier = Modifier) {
    Card(
        modifier = modifier,
        colors = CardDefaults.cardColors(containerColor = CardColor),
        border = BorderStroke(1.dp, Outline),
        shape = RoundedCornerShape(12.dp),
    ) {
        Column(Modifier.fillMaxWidth().padding(14.dp)) {
            Text(value, color = accent, fontSize = 26.sp, fontWeight = FontWeight.Bold)
            Text(label, color = TextMuted, fontSize = 12.sp)
        }
    }
}
