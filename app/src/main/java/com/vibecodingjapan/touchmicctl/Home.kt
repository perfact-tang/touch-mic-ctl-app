package com.vibecodingjapan.touchmicctl

import android.graphics.BitmapFactory
import android.os.Handler
import android.os.Looper
import android.view.MotionEvent
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.material.icons.automirrored.rounded.Undo
import androidx.compose.material.icons.automirrored.rounded.KeyboardReturn
import androidx.compose.foundation.*
import androidx.compose.foundation.interaction.*
import kotlinx.coroutines.delay
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.*
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.pointerInteropFilter
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.*
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.*
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties

val Lime = Color(0xFFBEF58B)
val Ink = Color(0xFF101214)
val Panel = Color(0xFF1B1E21)
val KeyCap = Color(0xFF25292D)
val Hairline = Color(0xFF363A3E)
val Grey = Color(0xFFADB3BA)
val White = Color(0xFFF1F4F6)
val Amber = Color(0xFFFFAC42)
val Coral = Color(0xFFFF947F)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TouchMic(app: MainActivity) {
    MaterialTheme(colorScheme = darkColorScheme(
        primary = Lime, onPrimary = Ink, background = Ink, surface = Panel,
        surfaceContainer = Panel, onSurface = White, onSurfaceVariant = Grey,
        secondaryContainer = Lime, onSecondaryContainer = Ink, outline = Grey, error = Coral
    )) {
        BoxWithConstraints(Modifier.fillMaxSize().background(Ink).safeDrawingPadding().padding(12.dp)) {
            val wide = maxWidth > maxHeight
            if (wide) {
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Box(Modifier.weight(1f)) {
                        PadArea(app, true, Modifier.fillMaxSize())
                        TopBar(app, true)
                    }
                    ShortcutBar(app, true, Modifier.width(76.dp).fillMaxHeight())
                }
            } else {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    TopBar(app, false)
                    PadArea(app, false, Modifier.weight(1f).fillMaxWidth())
                    ShortcutBar(app, false, Modifier.fillMaxWidth().height(82.dp))
                }
            }
        }
        val page = app.page
        if (page != null) {
            fun close() {
                if (page == Page.TEXT || page == Page.SCREENSHOT) app.commands.cancel()
                app.screenshotLoading = false
                app.page = if (app.page == Page.IMPORT) Page.BACKUP else null
            }
            ModalBottomSheet(
                onDismissRequest = { close() },
                sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
                containerColor = Panel, dragHandle = null
            ) {
                key(page, app.selected) { SheetContents(app, page, ::close) }
            }
        }
        val shot = app.screenshotBytes
        if (app.screenshotFullscreen && shot != null) {
            FullscreenScreenshotDialog(
                bytes = shot,
                saving = app.screenshotSaving,
                onSave = app::saveScreenshotToGallery
            ) {
                app.screenshotFullscreen = false
            }
        }
        AppUpdateDialogs(app)
    }
}

@Composable
private fun FullscreenScreenshotDialog(bytes: ByteArray, saving: Boolean, onSave: () -> Unit, onClose: () -> Unit) {
    val bitmap = remember(bytes) { BitmapFactory.decodeByteArray(bytes, 0, bytes.size)?.asImageBitmap() }
    var scale by remember(bytes) { mutableFloatStateOf(1f) }
    var offset by remember(bytes) { mutableStateOf(Offset.Zero) }
    Dialog(onDismissRequest = onClose, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Box(Modifier.fillMaxSize().background(Ink)) {
            if (bitmap != null) {
                Image(
                    bitmap = bitmap,
                    contentDescription = tr(R.string.pc_screenshot),
                    contentScale = ContentScale.Fit,
                    modifier = Modifier.fillMaxSize()
                        .pointerInput(bytes) {
                            detectTransformGestures { _, pan, zoom, _ ->
                                scale = (scale * zoom).coerceIn(1f, 5f)
                                offset = if (scale > 1f) offset + pan else Offset.Zero
                            }
                        }
                        .graphicsLayer(scaleX = scale, scaleY = scale, translationX = offset.x, translationY = offset.y)
                )
            }
            Row(
                Modifier.align(Alignment.TopEnd).safeDrawingPadding().padding(12.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                FilledTonalButton(onClick = onSave, enabled = !saving) {
                    Icon(Icons.Rounded.SaveAlt, null, Modifier.size(18.dp))
                    Spacer(Modifier.width(6.dp))
                    Text(tr(R.string.save))
                }
                IconButton(onClick = onClose, modifier = Modifier.background(Panel.copy(0.85f), CircleShape)) {
                    Icon(Icons.Rounded.Close, tr(R.string.close), tint = White)
                }
            }
        }
    }
}

@Composable
private fun TopBar(app: MainActivity, wide: Boolean) {
    val pad = app.pad
    val wifi = app.wifi
    val wifiOn = wifi.active != null
    val connected = app.connected
    val shape = RoundedCornerShape(24.dp)
    Row(Modifier.fillMaxWidth().padding(if (wide) 10.dp else 0.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Row(Modifier.clip(shape).background(if (wide) Ink else Color.Transparent)
            .clickable { if (pad.enabled) pad.refresh(); app.page = Page.DEVICES }
            .padding(start = 6.dp, top = 5.dp, bottom = 5.dp, end = 12.dp),
            verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(if (wide) 32.dp else 42.dp).background(
                if (connected) Lime else KeyCap, CircleShape), contentAlignment = Alignment.Center) {
                Icon(when {
                    wifiOn -> Icons.Rounded.Wifi
                    connected -> Icons.Rounded.BluetoothConnected
                    else -> Icons.Rounded.Bluetooth
                }, null, Modifier.size(22.dp), tint = if (connected) Ink else Lime)
            }
            Spacer(Modifier.width(10.dp))
            Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(when {
                        connected -> app.profile.name
                        pad.pending != null || wifi.pending != null -> tr(R.string.connecting)
                        else -> tr(R.string.disconnected)
                    }, Modifier.widthIn(max = if (wide) 145.dp else 154.dp),
                        color = White, fontWeight = FontWeight.SemiBold, fontSize = 16.sp,
                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Icon(Icons.Rounded.ExpandMore, null, Modifier.size(20.dp), tint = Grey)
                }
                if (!wide) Text(when {
                    wifiOn -> tr(R.string.wifi_connected_badge, app.profile.os)
                    connected -> tr(R.string.connected, app.profile.os)
                    pad.ready -> tr(R.string.select_pair)
                    pad.enabled -> tr(R.string.hid_starting)
                    else -> tr(R.string.bt_off)
                }, color = if (connected) Lime else Grey, fontSize = 12.sp)
            }
        }
        Spacer(Modifier.weight(1f))
        IconButton(onClick = { app.page = Page.HELP }) {
            Icon(Icons.Rounded.TouchApp, tr(R.string.gestures), tint = White)
        }
        IconButton(onClick = { app.captureScreenshot() }) {
            Icon(Icons.Rounded.ScreenshotMonitor, tr(R.string.pc_screenshot), tint = White)
        }
        IconButton(onClick = { app.page = Page.SETTINGS }) {
            Icon(Icons.Rounded.Settings, tr(R.string.settings), tint = White)
        }
    }
}

@Composable
private fun Wordmark() {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(3.dp)) {
        listOf(10, 21, 32, 21, 10).forEach {
            Box(Modifier.size(4.dp, it.dp).background(Lime, CircleShape))
        }
        Spacer(Modifier.width(5.dp))
        Text("TouchMic", color = White, fontSize = 27.sp, letterSpacing = (-0.9).sp,
            fontWeight = FontWeight.Bold)
    }
}

@OptIn(ExperimentalComposeUiApi::class)
@Composable
private fun PadArea(app: MainActivity, wide: Boolean, modifier: Modifier) {
    val pad = app.pad
    val density = LocalDensity.current.density
    val haptic = LocalHapticFeedback.current
    val gestures = remember(app.profile, app.activeAddress) { Gestures(app.profile, app.activeSink) }
    val hold = remember { Handler(Looper.getMainLooper()) }
    var touches by remember(gestures) { mutableStateOf(emptyList<Offset>()) }
    DisposableEffect(gestures) {
        onDispose { hold.removeCallbacksAndMessages(null); gestures.cancel() }
    }
    val shape = RoundedCornerShape(28.dp)
    Box(modifier.clip(shape).background(Panel).border(1.dp, Hairline, shape),
        contentAlignment = Alignment.Center) {
        Box(Modifier.matchParentSize().pointerInteropFilter { e ->
            fun points() = List(e.pointerCount) { Point(e.getX(it)/density, e.getY(it)/density) }
            val action = e.actionMasked
            if (action != MotionEvent.ACTION_MOVE) hold.removeCallbacksAndMessages(null)
            when (action) {
                MotionEvent.ACTION_DOWN, MotionEvent.ACTION_POINTER_DOWN -> {
                    gestures.down(points(), e.eventTime)
                    hold.postDelayed({
                        if (app.connected && gestures.hold())
                            haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                    }, 360)
                }
                MotionEvent.ACTION_MOVE -> gestures.move(points())
                MotionEvent.ACTION_POINTER_UP -> gestures.up(false, e.eventTime)
                MotionEvent.ACTION_UP -> gestures.up(true, e.eventTime)
                MotionEvent.ACTION_CANCEL -> gestures.cancel()
            }
            touches = if (action == MotionEvent.ACTION_CANCEL || action == MotionEvent.ACTION_UP)
                emptyList() else (0 until e.pointerCount).filterNot {
                    action == MotionEvent.ACTION_POINTER_UP && it == e.actionIndex
                }.map { Offset(e.getX(it), e.getY(it)) }
            true
        })
        Canvas(Modifier.fillMaxSize()) {
            val pitch = 19.dp.toPx()
            val nx = ((size.width / 2 - 13.dp.toPx()) / pitch).toInt()
            val ny = ((size.height / 2 - 13.dp.toPx()) / pitch).toInt()
            for (x in -nx..nx) for (y in -ny..ny) {
                drawCircle(Color(0xFF363A3D), 0.82.dp.toPx(), center + Offset(x*pitch,y*pitch))
            }
            val r = 5.dp.toPx()
            for (x in listOf(-1,1)) for (y in if (wide) listOf(1) else listOf(-1,1)) {
                val c = center + Offset(x*(center.x - 24.dp.toPx()),y*(center.y - 24.dp.toPx()))
                drawLine(Grey.copy(.46f), c - Offset(r,0f), c + Offset(r,0f), 1.dp.toPx())
                drawLine(Grey.copy(.46f), c - Offset(0f,r), c + Offset(0f,r), 1.dp.toPx())
            }
            touches.forEach {
                drawCircle(Lime.copy(.14f), 30.dp.toPx(), it)
                drawCircle(Lime.copy(.72f), 5.dp.toPx(), it)
            }
        }
        if (!app.connected) {
            Column(Modifier.padding(top = if (wide) 28.dp else 0.dp),
                horizontalAlignment = Alignment.CenterHorizontally) {
                Wordmark()
                Spacer(Modifier.height(12.dp))
                Text(if (pad.ready) tr(R.string.select_prompt) else tr(R.string.intro),
                    color = Grey, fontSize = 14.sp)
                Spacer(Modifier.height(20.dp))
                Button(onClick = {
                    if (pad.enabled) app.page = Page.DEVICES else app.startBluetooth()
                }, contentPadding = PaddingValues(horizontal = 23.dp, vertical = 13.dp)) {
                    Icon(if (pad.ready) Icons.Rounded.Computer else Icons.Rounded.Bluetooth,
                        null, Modifier.size(20.dp))
                    Spacer(Modifier.width(6.dp))
                    Text(if (pad.ready) tr(R.string.select_pc) else tr(R.string.enable_bt), fontWeight = FontWeight.Bold)
                }
                Spacer(Modifier.height(10.dp))
                OutlinedButton(onClick = { app.openWifiScan() },
                    contentPadding = PaddingValues(horizontal = 20.dp, vertical = 10.dp)) {
                    Icon(Icons.Rounded.Wifi, null, Modifier.size(18.dp))
                    Spacer(Modifier.width(6.dp))
                    Text(tr(R.string.wifi_scan_btn))
                }
            }
        }
        if (!wide) Text(if (app.keyboardMode) tr(R.string.hold_mic) else tr(R.string.hold_keyboard),
            Modifier.align(Alignment.BottomCenter).padding(bottom = 16.dp), color = Grey.copy(.74f),
            fontSize = 12.sp, letterSpacing = 1.sp)
    }
}

@Composable
private fun KeyButton(app: MainActivity, position: Int, modifier: Modifier) {
    val p = app.profile
    val index = p.slot(position)
    val shortcut = p.keys[index]
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    var repeating by remember(app.activeAddress, shortcut, app.page, app.holdGeneration) { mutableStateOf(false) }
    LaunchedEffect(pressed, repeating) {
        if (!pressed) repeating = false
        while (repeating && pressed) {
            app.holdPulse(shortcut)
            delay(96)
        }
    }
    val haptic = LocalHapticFeedback.current
    val shape = RoundedCornerShape(19.dp)
    Column(modifier.clip(shape).background(if (pressed) Color(0xFF38462F) else KeyCap)
        .border(1.dp, if (pressed) Lime else Hairline, shape)
        .combinedClickable(interactionSource = interaction, indication = LocalIndication.current,
            onLongClickLabel = when (position) { 2 -> tr(R.string.hold_repeat); 3 -> tr(R.string.switch_key); else -> tr(R.string.edit_key) },
            onLongClick = {
                when {
                    position == 3 -> app.page = Page.PICKER
                    position != 2 || !app.connected -> app.edit(index)
                    shortcut.nativeFn && (!p.mac || app.mic.state != MicState.OFF) -> app.pressShortcut(shortcut)
                    else -> repeating = true
                }
            },
            onClick = {
                if (!app.connected) app.edit(index)
                else {
                    haptic.performHapticFeedback(HapticFeedbackType.KeyboardTap)
                    app.pressShortcut(shortcut)
                }
            }),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(4.dp, Alignment.CenterVertically)) {
        Box(Modifier.height(24.dp).fillMaxWidth(), contentAlignment = Alignment.Center) {
            ShortcutSymbol(shortcut, p.os)
            if (position == 3) Icon(Icons.Rounded.ArrowDropDown, tr(R.string.key_number, index+1),
                Modifier.align(Alignment.TopEnd).size(14.dp), tint = Grey)
        }
        Text(shortcut.displayName(index) + if (shortcut.repeat > 1) " ×${shortcut.repeat}" else "",
            fontSize = 12.sp, lineHeight = 14.sp, color = Grey, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
private fun MicButton(app: MainActivity, modifier: Modifier) {
    val status = app.mic.state
    val live = status == MicState.LIVE
    val keyboard = app.keyboardMode
    val color = when { keyboard -> Amber; live -> Coral; else -> Lime }
    val haptic = LocalHapticFeedback.current
    val action = when {
        keyboard -> tr(R.string.enter_text)
        live -> tr(R.string.disable_mic)
        status == MicState.CONNECTING -> tr(R.string.cancel_connect)
        else -> tr(R.string.enable_mic)
    }
    Box(modifier.aspectRatio(1f).clip(CircleShape)
        .border(if (live) (2 + app.mic.level * 4).dp else 1.dp, color.copy(.55f), CircleShape)
        .combinedClickable(onClickLabel = action,
            onLongClickLabel = if (keyboard) tr(R.string.switch_mic) else tr(R.string.switch_keyboard),
            onLongClick = { app.toggleKeyboardMode() },
            onClick = {
                haptic.performHapticFeedback(HapticFeedbackType.KeyboardTap)
                if (keyboard) {
                    app.sendError = 0
                    app.page = Page.TEXT
                } else app.toggleMic()
            })
        .padding(5.dp).background(if (live || keyboard) color else Color(0xFF283529), CircleShape),
        contentAlignment = Alignment.Center) {
        when {
            keyboard -> Icon(Icons.Rounded.Keyboard, action, Modifier.size(30.dp), tint = Ink)
            status == MicState.CONNECTING -> CircularProgressIndicator(Modifier.size(27.dp), strokeWidth = 2.dp)
            else -> Icon(if (live) Icons.Rounded.Mic else Icons.Rounded.MicOff,
                action, Modifier.size(29.dp), tint = if (live) Ink else Lime)
        }
    }
}

@Composable
private fun ShortcutBar(app: MainActivity, wide: Boolean, modifier: Modifier) {
    if (wide) {
        Column(modifier, verticalArrangement = Arrangement.spacedBy(7.dp),
            horizontalAlignment = Alignment.CenterHorizontally) {
            for (i in 0..4) {
                if (i == 2) MicButton(app, Modifier.weight(1.16f, false))
                else KeyButton(app, if (i < 2) i else i - 1, Modifier.weight(1f).fillMaxWidth())
            }
        }
    } else {
        Row(modifier, horizontalArrangement = Arrangement.spacedBy(7.dp), verticalAlignment = Alignment.CenterVertically) {
            for (i in 0..4) {
                if (i == 2) MicButton(app, Modifier.weight(1.2f, false))
                else KeyButton(app, if (i < 2) i else i - 1, Modifier.weight(1f).fillMaxHeight())
            }
        }
    }
}
