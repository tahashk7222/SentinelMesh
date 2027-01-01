package com.sentinelmesh.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import com.sentinelmesh.app.ui.AppRoot
import com.sentinelmesh.app.ui.theme.SentinelTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val repository = (application as SentinelApp).repository
        setContent {
            SentinelTheme {
                AppRoot(repository)
            }
        }
    }
}
