package com.sentinelmesh.app

import android.app.Application
import com.sentinelmesh.app.data.Repository

class SentinelApp : Application() {
    lateinit var repository: Repository
        private set

    override fun onCreate() {
        super.onCreate()
        repository = Repository(this)
    }
}
