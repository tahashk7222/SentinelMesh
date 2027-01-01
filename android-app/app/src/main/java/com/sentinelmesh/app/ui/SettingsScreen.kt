package com.sentinelmesh.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.sentinelmesh.app.data.Repository
import com.sentinelmesh.app.ui.theme.SevHigh
import com.sentinelmesh.app.ui.theme.TextMuted

@Composable
fun SettingsScreen(repository: Repository) {
    val vm: SettingsViewModel = viewModel(factory = factoryOf { SettingsViewModel(repository) })
    val rules by vm.state.collectAsState()
    val session by repository.session.collectAsState()
    LaunchedEffect(Unit) { vm.refresh() }

    Column(Modifier.fillMaxSize()) {
        ScreenHeader("Settings")
        LazyColumn(
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            item {
                SectionCard {
                    SectionTitle("Account")
                    LabelValue("Signed in as", session?.username ?: "-")
                    LabelValue("Role", if (session?.isAdmin == true) "Administrator" else "View-only")
                    LabelValue("Backend", repository.backendUrl)
                    Spacer(Modifier.height(12.dp))
                    OutlinedButton(onClick = { repository.logout() }, modifier = Modifier.fillMaxWidth()) {
                        Text("Sign out", color = SevHigh)
                    }
                    Spacer(Modifier.height(4.dp))
                    Text("To change the backend address, sign out and edit it on the sign-in screen.", color = TextMuted, fontSize = 12.sp)
                }
            }
            item {
                SectionCard {
                    SectionTitle("Detection rules")
                    when (val s = rules) {
                        is UiState.Loading -> Text("Loading...", color = TextMuted)
                        is UiState.Error -> Text(s.message, color = SevHigh, fontSize = 13.sp)
                        is UiState.Success -> s.data.forEach { rule ->
                            Row(Modifier.padding(vertical = 6.dp)) {
                                SeverityBadge(rule.severity)
                                Spacer(Modifier.width(8.dp))
                                Column(Modifier.weight(1f)) {
                                    Text("${rule.ruleId} · ${rule.name}", fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                                    Text(rule.description, color = TextMuted, fontSize = 12.sp)
                                }
                            }
                        }
                    }
                }
            }
            item {
                SectionCard {
                    SectionTitle("About and limitations")
                    Text(
                        "SentinelMesh 0.1.0 is an educational, local-first monitoring prototype, not an antivirus " +
                            "or enterprise EDR. Incidents are indicators for review based on documented rules, not " +
                            "proof of compromise. The app never blocks, deletes or changes anything on the endpoint. " +
                            "Simulated incidents come from clearly labelled test events.",
                        fontSize = 13.sp,
                    )
                    Spacer(Modifier.height(8.dp))
                    Text(
                        "Your sign-in token is kept in memory only and is cleared when you sign out or close the app.",
                        color = TextMuted,
                        fontSize = 12.sp,
                    )
                }
            }
        }
    }
}
