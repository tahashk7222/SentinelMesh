package com.sentinelmesh.app.ui

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.sentinelmesh.app.data.Repository
import com.sentinelmesh.app.ui.theme.TextMuted

@Composable
fun IncidentsScreen(repository: Repository, onOpenIncident: (String) -> Unit) {
    val vm: IncidentsViewModel = viewModel(factory = factoryOf { IncidentsViewModel(repository) })
    val state by vm.state.collectAsState()
    val refreshing by vm.refreshing.collectAsState()
    val status by vm.status.collectAsState()
    val severity by vm.severity.collectAsState()
    PollWhileVisible { vm.refresh() }

    Column(Modifier.fillMaxSize()) {
        ScreenHeader("Incidents", refreshing = refreshing, onRefresh = vm::refresh)
        FilterRow(
            options = listOf(null to "All", "OPEN" to "Open", "INVESTIGATING" to "Investigating", "RESOLVED" to "History"),
            selected = status,
            onSelect = vm::setStatus,
        )
        FilterRow(
            options = listOf(null to "Any severity", "HIGH" to "High", "MEDIUM" to "Medium", "LOW" to "Low"),
            selected = severity,
            onSelect = vm::setSeverity,
        )
        when (val s = state) {
            is UiState.Loading -> LoadingView()
            is UiState.Error -> ErrorView(s.message, vm::refresh)
            is UiState.Success -> {
                val page = s.data
                LazyColumn(
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    item {
                        Text("${page.total} incident(s), newest first", color = TextMuted, fontSize = 12.sp)
                    }
                    if (page.items.isEmpty()) {
                        item { EmptyView("No incidents match these filters.") }
                    } else {
                        items(page.items, key = { it.id }) { incident ->
                            IncidentCard(incident) { onOpenIncident(incident.id) }
                        }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun FilterRow(options: List<Pair<String?, String>>, selected: String?, onSelect: (String?) -> Unit) {
    Row(
        modifier = Modifier.horizontalScroll(rememberScrollState()).padding(horizontal = 16.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        options.forEach { (value, label) ->
            FilterChip(
                selected = selected == value,
                onClick = { onSelect(value) },
                label = { Text(label) },
            )
        }
    }
}
