package fr.pprriieeuurr.bdstyler

import android.content.Context
import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject

/** Starts the Python core and shows what it says of itself: the first step of the application. */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            MaterialTheme(if (isSystemInDarkTheme()) darkColorScheme() else lightColorScheme()) {
                Surface(Modifier.fillMaxSize()) {
                    val info by produceState<Result<JSONObject>?>(null) {
                        value = environmentInfo(applicationContext)
                    }
                    EnvironmentScreen(info)
                }
            }
        }
    }
}

/** What `bridge.get_environment_info()` answers, or the error that prevented it. */
private suspend fun environmentInfo(context: Context): Result<JSONObject> =
    withContext(Dispatchers.Default) { // the first start unpacks the standard library
        runCatching {
            val bridge = python(context).getModule("bdstyler_android.bridge")
            JSONObject(bridge.callAttr("get_environment_info").toString())
        }.onFailure { Log.e("BDStyler", "The Python core did not start", it) }
    }

/** Python, started once per process: the activity may be created again meanwhile. */
@Synchronized
private fun python(context: Context): Python {
    if (!Python.isStarted()) Python.start(AndroidPlatform(context))
    return Python.getInstance()
}

/** `info` is null while Python starts. */
@Composable
private fun EnvironmentScreen(info: Result<JSONObject>?) {
    SelectionContainer {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .safeDrawingPadding()
                .padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(stringResource(R.string.app_name), style = MaterialTheme.typography.headlineLarge)
            when {
                info == null -> Text(stringResource(R.string.starting))
                info.isSuccess -> Environment(info.getOrThrow())
                else -> {
                    ErrorText(stringResource(R.string.failed))
                    Text(
                        info.exceptionOrNull()!!.stackTraceToString(),
                        fontFamily = FontFamily.Monospace,
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
            }
        }
    }
}

@Composable
private fun Environment(info: JSONObject) {
    Text("BDStyler ${info.getString("bdstyler")}")
    Text("Python ${info.getString("python")}")
    val imports = info.getJSONObject("imports")
    for (name in imports.keys()) {
        if (imports.isNull(name)) Text("✓ $name") else ErrorText("✗ $name — ${imports.getString(name)}")
    }
}

@Composable
private fun ErrorText(text: String) = Text(text, color = MaterialTheme.colorScheme.error)
