package com.sentinelmesh.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

// Dark navy/charcoal with one restrained teal accent.
val Navy = Color(0xFF0B1220)
val Charcoal = Color(0xFF151D2E)
val CardColor = Color(0xFF1B2538)
val Outline = Color(0xFF2B3750)
val Teal = Color(0xFF14B8A6)
val TextPrimary = Color(0xFFE6EBF5)
val TextMuted = Color(0xFF9AA6BC)

// Severity colours always come with a text label, never colour alone.
val SevHigh = Color(0xFFEF4444)
val SevMedium = Color(0xFFF59E0B)
val SevLow = Color(0xFF60A5FA)
val Ok = Color(0xFF22C55E)

private val colors = darkColorScheme(
    primary = Teal,
    onPrimary = Navy,
    secondary = Teal,
    onSecondary = Navy,
    background = Navy,
    onBackground = TextPrimary,
    surface = Charcoal,
    onSurface = TextPrimary,
    surfaceVariant = CardColor,
    onSurfaceVariant = TextMuted,
    outline = Outline,
    error = SevHigh,
)

@Composable
fun SentinelTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = colors, typography = Typography(), content = content)
}
