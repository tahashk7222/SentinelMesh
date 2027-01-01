package com.sentinelmesh.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.sentinelmesh.app.data.IncidentDetail
import com.sentinelmesh.app.data.Repository
import com.sentinelmesh.app.data.Transitions
import com.sentinelmesh.app.ui.theme.Outline
import com.sentinelmesh.app.ui.theme.SevHigh
import com.sentinelmesh.app.ui.theme.SevMedium
import com.sentinelmesh.app.ui.theme.Teal
import com.sentinelmesh.app.ui.theme.TextMuted

private fun actionLabel(target: String, current: String): String = when (target) {
    "INVESTIGATING" -> "Start investigating"
    "RESOLVED" -> "Resolve"
    "OPEN" -> if (current == "RESOLVED") "Reopen" else "Move back to open"
    else -> target
}

@Composable
fun IncidentDetailScreen(repository: Repository, incidentId: String, onBack: () -> Unit) {
    val vm: IncidentDetailViewModel = viewModel(
        key = "incident-$incidentId",
        factory = factoryOf { IncidentDetailViewModel(repository, incidentId) },
    )
    val state by vm.state.collectAsState()
    val refreshing by vm.refreshing.collectAsState()
    val updating by vm.updating.collectAsState()
    val actionError by vm.actionError.collectAsState()
    var pendingStatus by remember { mutableStateOf<String?>(null) }
    val session by repository.session.collectAsState()
    val canEdit = session?.isAdmin == true
    PollWhileVisible(intervalMs = 30_000) { vm.refresh() }

    Column(Modifier.fillMaxSize()) {
        ScreenHeader("Incident", refreshing = refreshing, onRefresh = vm::refresh, onBack = onBack)
        when (val s = state) {
            is UiState.Loading -> LoadingView()
            is UiState.Error -> ErrorView(s.message, vm::refresh)
            is UiState.Success -> DetailContent(
                detail = s.data,
                updating = updating,
                canEdit = canEdit,
                actionError = actionError,
                onAction = { pendingStatus = it },
            )
        }
    }

    val target = pendingStatus
    val current = (state as? UiState.Success<IncidentDetail>)?.data?.summary?.status
    if (target != null && current != null) {
        StatusDialog(
            title = actionLabel(target, current),
            requireNote = target == "RESOLVED",
            onDismiss = { pendingStatus = null },
            onConfirm = { note ->
                vm.changeStatus(target, note) { pendingStatus = null }
            },
            busy = updating,
        )
    }
}

@Composable
private fun DetailContent(
    detail: IncidentDetail,
    updating: Boolean,
    canEdit: Boolean,
    actionError: String?,
    onAction: (String) -> Unit,
) {
    val inc = detail.summary
    LazyColumn(
        contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            SectionCard {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    SeverityBadge(inc.severity)
                    Spacer(Modifier.width(6.dp))
                    StatusBadge(inc.status)
                    if (inc.isSimulated) {
                        Spacer(Modifier.width(6.dp))
                        SimulatedBadge()
                    }
                }
                Spacer(Modifier.height(10.dp))
                Text(inc.title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(6.dp))
                Text(inc.summary, color = TextMuted)
                Spacer(Modifier.height(10.dp))
                LabelValue("Rule", "${inc.ruleId} · ${detail.explanation.ruleName}")
                LabelValue("Device", inc.deviceName)
                LabelValue("Created", formatTime(inc.createdAt))
                LabelValue("Updated", formatTime(inc.updatedAt))
                if (inc.resolvedAt != null) LabelValue("Resolved", formatTime(inc.resolvedAt))
                if (inc.isSimulated) {
                    Spacer(Modifier.height(6.dp))
                    Text("Raised from labelled simulation events, not real telemetry.", color = SevMedium, fontSize = 12.sp)
                }
            }
        }

        item {
            SectionCard {
                SectionTitle("Actions")
                if (actionError != null) {
                    Text(actionError, color = SevHigh, fontSize = 13.sp)
                    Spacer(Modifier.height(8.dp))
                }
                if (!canEdit) {
                    Text(
                        "View-only account: you can review this incident, but only an administrator can change its status.",
                        color = TextMuted,
                        fontSize = 13.sp,
                    )
                }
                if (canEdit) Transitions.from(inc.status).forEachIndexed { index, target ->
                    val label = actionLabel(target, inc.status)
                    if (index == 0) {
                        Button(onClick = { onAction(target) }, enabled = !updating, modifier = Modifier.fillMaxWidth()) { Text(label) }
                    } else {
                        OutlinedButton(onClick = { onAction(target) }, enabled = !updating, modifier = Modifier.fillMaxWidth()) { Text(label) }
                    }
                }
            }
        }

        item {
            SectionCard {
                SectionTitle("Why this was raised")
                Text(detail.explanation.reason)
                Spacer(Modifier.height(8.dp))
                Text("Threshold: ${detail.explanation.thresholdRationale}", color = TextMuted, fontSize = 13.sp)
                Spacer(Modifier.height(12.dp))
                Text("Recommended checks", fontWeight = FontWeight.SemiBold)
                detail.explanation.guidance.forEachIndexed { i, step ->
                    Text("${i + 1}. $step", fontSize = 14.sp, modifier = Modifier.padding(top = 4.dp))
                }
                Spacer(Modifier.height(10.dp))
                Text(detail.explanation.disclaimer, color = Teal, fontSize = 12.sp)
            }
        }

        item {
            SectionCard {
                SectionTitle("Evidence (${detail.evidence.size})")
                if (detail.evidence.isEmpty()) {
                    Text("This rule is based on device state (missed heartbeats), not individual events.", color = TextMuted, fontSize = 13.sp)
                }
                detail.evidence.forEachIndexed { i, e ->
                    if (i > 0) HorizontalDivider(Modifier.padding(vertical = 8.dp))
                    Text(
                        "${prettyEventType(e.eventType)}${if (e.isTest) "  [simulated]" else ""}",
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 14.sp,
                    )
                    Text("${formatTime(e.observedAt)} · source: ${e.source}", color = TextMuted, fontSize = 12.sp)
                    e.metadata.forEach { (k, v) -> LabelValue(k, v) }
                }
            }
        }

        item {
            SectionCard {
                SectionTitle("Timeline")
                val lastIndex = detail.history.size - 1
                detail.history.forEachIndexed { i, h ->
                    val change = if (h.previousStatus == null || h.previousStatus == h.newStatus) {
                        prettyStatus(h.newStatus)
                    } else {
                        "${prettyStatus(h.previousStatus)} → ${prettyStatus(h.newStatus)}"
                    }
                    Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min)) {
                        // Dot and connecting line
                        Column(
                            modifier = Modifier.width(18.dp).fillMaxHeight(),
                            horizontalAlignment = Alignment.CenterHorizontally,
                        ) {
                            Spacer(Modifier.height(4.dp))
                            StatusDot(statusColor(h.newStatus), 12.dp)
                            if (i < lastIndex) {
                                Box(Modifier.width(2.dp).weight(1f).background(Outline))
                            }
                        }
                        Spacer(Modifier.width(12.dp))
                        Column(Modifier.weight(1f).padding(bottom = if (i < lastIndex) 16.dp else 0.dp)) {
                            Text(change, fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                            Text("${formatTime(h.createdAt)} · ${h.username ?: "system"}", color = TextMuted, fontSize = 12.sp)
                            if (h.note.isNotBlank()) Text(h.note, fontSize = 14.sp, modifier = Modifier.padding(top = 2.dp))
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun StatusDialog(
    title: String,
    requireNote: Boolean,
    busy: Boolean,
    onDismiss: () -> Unit,
    onConfirm: (String) -> Unit,
) {
    var note by remember { mutableStateOf("") }
    AlertDialog(
        onDismissRequest = { if (!busy) onDismiss() },
        title = { Text(title) },
        text = {
            Column {
                Text(
                    if (requireNote) "Describe what you checked and why it is resolved." else "Optional note for the timeline.",
                    color = TextMuted,
                    fontSize = 13.sp,
                )
                Spacer(Modifier.height(8.dp))
                OutlinedTextField(
                    value = note,
                    onValueChange = { if (it.length <= 1000) note = it },
                    label = { Text(if (requireNote) "Resolution note (required)" else "Note") },
                    minLines = 2,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        },
        confirmButton = {
            TextButton(
                onClick = { onConfirm(note.trim()) },
                enabled = !busy && (!requireNote || note.isNotBlank()),
            ) { Text(if (busy) "Saving..." else "Confirm") }
        },
        dismissButton = {
            TextButton(onClick = onDismiss, enabled = !busy) { Text("Cancel") }
        },
    )
}
