package com.sentinelmesh.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.sentinelmesh.app.data.Device
import com.sentinelmesh.app.data.Repository
import com.sentinelmesh.app.ui.theme.TextMuted

@Composable
fun DevicesScreen(repository: Repository) {
    val vm: DevicesViewModel = viewModel(factory = factoryOf { DevicesViewModel(repository) })
    val state by vm.state.collectAsState()
    val refreshing by vm.refreshing.collectAsState()
    PollWhileVisible { vm.refresh() }

    Column(Modifier.fillMaxSize()) {
        ScreenHeader("Devices", refreshing = refreshing, onRefresh = vm::refresh)
        when (val s = state) {
            is UiState.Loading -> LoadingView()
            is UiState.Error -> ErrorView(s.message, vm::refresh)
            is UiState.Success -> LazyColumn(
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                if (s.data.isEmpty()) {
                    item { EmptyView("No devices enrolled. Use 'python -m app.cli enroll-device' on the backend.") }
                } else {
                    items(s.data, key = { it.id }) { DeviceCard(it) }
                }
                item {
                    Text(
                        "Stale or offline means the device stopped sending heartbeats. That is a connectivity " +
                            "signal, not a sign of compromise.",
                        color = TextMuted,
                        fontSize = 12.sp,
                    )
                }
            }
        }
    }
}

@Composable
private fun DeviceCard(device: Device) {
    SectionCard {
        Row(verticalAlignment = Alignment.CenterVertically) {
            StatusDot(statusColor(device.status), 12.dp)
            Spacer(Modifier.width(10.dp))
            Text(
                device.displayName,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
                modifier = Modifier.weight(1f),
            )
            StatusBadge(device.status)
        }
        Spacer(Modifier.height(8.dp))
        LabelValue("OS", device.os)
        LabelValue("Last heartbeat", "${formatTime(device.lastSeenAt)} (${timeAgo(device.lastSeenAt)})")
        LabelValue("Enrolled", formatTime(device.enrolledAt))
        LabelValue("Agent version", device.agentVersion ?: "-")
        LabelValue("Queued events", device.queueDepth.toString())
        LabelValue("Dropped events", device.droppedEvents.toString())
        if (device.collectors.isNotEmpty()) {
            Spacer(Modifier.height(8.dp))
            Text("Collectors", fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
            device.collectors.forEach { (name, state) ->
                Row(Modifier.padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
                    StatusDot(collectorColor(state), 8.dp)
                    Spacer(Modifier.width(8.dp))
                    Text(name.replace('_', ' '), fontSize = 13.sp, modifier = Modifier.weight(1f))
                    Text(state, color = collectorColor(state), fontSize = 13.sp)
                }
            }
        }
    }
}
