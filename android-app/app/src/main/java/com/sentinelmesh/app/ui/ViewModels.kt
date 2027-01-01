package com.sentinelmesh.app.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.sentinelmesh.app.data.ApiException
import com.sentinelmesh.app.data.Dashboard
import com.sentinelmesh.app.data.Device
import com.sentinelmesh.app.data.IncidentDetail
import com.sentinelmesh.app.data.IncidentPage
import com.sentinelmesh.app.data.Repository
import com.sentinelmesh.app.data.Rule
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed interface UiState<out T> {
    data object Loading : UiState<Nothing>
    data class Error(val message: String) : UiState<Nothing>
    data class Success<T>(val data: T) : UiState<T>
}

fun Throwable.userMessage(): String = when (this) {
    is ApiException -> message ?: "Request failed."
    else -> message ?: "Unexpected error."
}

/** Creates a ViewModel factory from a lambda (keeps the app free of a DI framework). */
inline fun <reified VM : ViewModel> factoryOf(crossinline builder: () -> VM): ViewModelProvider.Factory =
    object : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T = builder() as T
    }

/** Base for screens that load one piece of data and can refresh it. */
abstract class LoadViewModel<T>(protected val repository: Repository) : ViewModel() {
    private val _state = MutableStateFlow<UiState<T>>(UiState.Loading)
    val state: StateFlow<UiState<T>> = _state.asStateFlow()

    private val _refreshing = MutableStateFlow(false)
    val refreshing: StateFlow<Boolean> = _refreshing.asStateFlow()

    protected abstract suspend fun fetch(): T

    fun refresh() {
        if (_refreshing.value) return
        viewModelScope.launch {
            _refreshing.value = true
            // Keep showing old data while refreshing; only show a spinner on first load.
            if (_state.value !is UiState.Success) _state.value = UiState.Loading
            try {
                _state.value = UiState.Success(fetch())
            } catch (e: Exception) {
                _state.value = UiState.Error(e.userMessage())
            } finally {
                _refreshing.value = false
            }
        }
    }
}

class DashboardViewModel(repository: Repository) : LoadViewModel<Dashboard>(repository) {
    override suspend fun fetch() = repository.dashboard()
}

class DevicesViewModel(repository: Repository) : LoadViewModel<List<Device>>(repository) {
    override suspend fun fetch() = repository.devices()
}

class SettingsViewModel(repository: Repository) : LoadViewModel<List<Rule>>(repository) {
    override suspend fun fetch() = repository.rules()
}

class IncidentsViewModel(repository: Repository) : LoadViewModel<IncidentPage>(repository) {
    private val _status = MutableStateFlow<String?>(null)
    val status: StateFlow<String?> = _status.asStateFlow()
    private val _severity = MutableStateFlow<String?>(null)
    val severity: StateFlow<String?> = _severity.asStateFlow()

    override suspend fun fetch() = repository.incidents(_status.value, _severity.value)

    fun setStatus(value: String?) {
        _status.value = value
        refresh()
    }

    fun setSeverity(value: String?) {
        _severity.value = value
        refresh()
    }
}

class IncidentDetailViewModel(repository: Repository, private val incidentId: String) :
    LoadViewModel<IncidentDetail>(repository) {

    private val _actionError = MutableStateFlow<String?>(null)
    val actionError: StateFlow<String?> = _actionError.asStateFlow()
    private val _updating = MutableStateFlow(false)
    val updating: StateFlow<Boolean> = _updating.asStateFlow()

    override suspend fun fetch() = repository.incident(incidentId)

    fun changeStatus(newStatus: String, note: String, onDone: () -> Unit) {
        if (_updating.value) return
        viewModelScope.launch {
            _updating.value = true
            _actionError.value = null
            try {
                repository.updateStatus(incidentId, newStatus, note)
                refresh()
                onDone()
            } catch (e: Exception) {
                _actionError.value = e.userMessage()
            } finally {
                _updating.value = false
            }
        }
    }

    fun clearActionError() {
        _actionError.value = null
    }
}

class LoginViewModel(private val repository: Repository) : ViewModel() {
    private val _loading = MutableStateFlow(false)
    val loading: StateFlow<Boolean> = _loading.asStateFlow()
    private val _error = MutableStateFlow<String?>(null)
    val error: StateFlow<String?> = _error.asStateFlow()

    val initialUrl: String get() = repository.backendUrl
    val initialUsername: String get() = repository.lastUsername

    fun login(url: String, username: String, password: String) {
        if (username.isBlank() || password.isEmpty()) {
            _error.value = "Enter your username and password."
            return
        }
        if (!url.startsWith("http://") && !url.startsWith("https://")) {
            _error.value = "Backend address must start with http:// or https://"
            return
        }
        viewModelScope.launch {
            _loading.value = true
            _error.value = null
            try {
                repository.backendUrl = url
                repository.login(username, password)
            } catch (e: Exception) {
                _error.value = e.userMessage()
            } finally {
                _loading.value = false
            }
        }
    }
}
