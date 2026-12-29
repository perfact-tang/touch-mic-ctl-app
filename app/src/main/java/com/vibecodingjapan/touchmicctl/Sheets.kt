package com.vibecodingjapan.touchmicctl

import android.annotation.SuppressLint
import android.graphics.BitmapFactory
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.BluetoothSearching
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.*

@Composable
fun SheetContents(app: MainActivity, page: Page, close: () -> Unit) {
    val title = when (page) {
        Page.DEVICES -> tr(R.string.connect)
        Page.SETTINGS -> tr(R.string.settings)
        Page.MIC -> tr(R.string.external_mic)
        Page.TEXT -> tr(R.string.send_text)
        Page.PICKER -> tr(R.string.switch_fourth)
        Page.KEY -> tr(R.string.shortcut_number, app.keyIndex + 1)
        Page.HELP -> tr(R.string.gestures)
        Page.BACKUP -> tr(R.string.transfer)
        Page.IMPORT -> tr(R.string.choose_import)
        Page.SCREENSHOT -> tr(R.string.pc_screenshot)
    }
    Column(Modifier.fillMaxWidth().imePadding().verticalScroll(rememberScrollState())
        .padding(start = 22.dp, end = 22.dp, top = 12.dp, bottom = 26.dp),
        verticalArrangement = Arrangement.spacedBy(if (page == Page.KEY) 6.dp else 12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(title, Modifier.weight(1f), fontWeight = FontWeight.Bold, fontSize = 22.sp)
            IconButton(onClick = close) { Icon(Icons.Rounded.Close, tr(R.string.close)) }
        }
        when (page) {
            Page.DEVICES -> Devices(app)
            Page.SETTINGS -> Settings(app)
            Page.MIC -> MicSetup(app)
            Page.TEXT -> TextComposer(app)
            Page.PICKER -> FourthPicker(app)
            Page.KEY -> EditKey(app)
            Page.HELP -> GestureHelp()
            Page.BACKUP -> Migration(app, false)
            Page.IMPORT -> Migration(app, true)
            Page.SCREENSHOT -> ScreenshotSheet(app)
        }
    }
}

@Composable
private fun Note(text: String) = Text(text, color = Grey, fontSize = 14.sp, lineHeight = 21.sp)

@Composable
private fun Caption(text: String) = Text(text, color = Lime, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)

@Composable
private fun Action(label: String, icon: ImageVector, detail: String = "", click: () -> Unit) {
    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(KeyCap)
        .clickable(onClick = click).padding(15.dp), verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, null, tint = Lime, modifier = Modifier.size(21.dp))
        Spacer(Modifier.width(13.dp))
        Column(Modifier.weight(1f)) {
            Text(label, fontWeight = FontWeight.Medium)
            if (detail.isNotEmpty()) Note(detail)
        }
        Icon(Icons.Rounded.ChevronRight, null, tint = Grey)
    }
}

@Composable
private fun Toggle(label: String, value: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(label, Modifier.weight(1f))
        Switch(checked = value, onCheckedChange = onChange)
    }
}

@Composable
private fun DeviceRow(
    name: String,
    icon: ImageVector,
    modeTag: String,
    detail: String,
    active: Boolean,
    click: () -> Unit
) {
    val shape = RoundedCornerShape(16.dp)
    val bg = if (active) Lime.copy(alpha = 0.12f) else KeyCap
    val borderColor = if (active) Lime.copy(alpha = 0.4f) else Hairline.copy(alpha = 0.5f)
    Row(
        Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(bg)
            .border(1.dp, borderColor, shape)
            .clickable(onClick = click)
            .height(IntrinsicSize.Min),
        verticalAlignment = Alignment.CenterVertically
    ) {
        if (active) {
            Box(
                Modifier
                    .width(5.dp)
                    .fillMaxHeight()
                    .background(Lime)
            )
        }
        Row(
            Modifier
                .weight(1f)
                .padding(horizontal = 14.dp, vertical = 13.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                icon,
                null,
                tint = if (active) Lime else Grey,
                modifier = Modifier.size(22.dp)
            )
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        name,
                        fontWeight = if (active) FontWeight.SemiBold else FontWeight.Medium,
                        color = White,
                        maxLines = 1,
                        overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f, fill = false)
                    )
                    Text(
                        modeTag,
                        color = if (active) Ink else Grey,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.SemiBold,
                        modifier = Modifier
                            .clip(RoundedCornerShape(6.dp))
                            .background(if (active) Lime else Panel)
                            .padding(horizontal = 6.dp, vertical = 2.dp)
                    )
                }
                Note(detail)
            }
            Icon(
                if (active) Icons.Rounded.CheckCircle else Icons.Rounded.ChevronRight,
                null,
                tint = if (active) Lime else Grey,
                modifier = Modifier.size(20.dp)
            )
        }
    }
}

@Composable
private fun ModeTabs(selectedTab: Int, onSelect: (Int) -> Unit) {
    val tabs = listOf(
        Pair(tr(R.string.wifi_tab), Icons.Rounded.Wifi),
        Pair(tr(R.string.bluetooth_tab), Icons.Rounded.Bluetooth)
    )
    Row(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .background(KeyCap)
            .padding(4.dp),
        horizontalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        tabs.forEachIndexed { idx, (label, icon) ->
            val selected = idx == selectedTab
            Row(
                Modifier
                    .weight(1f)
                    .clip(RoundedCornerShape(10.dp))
                    .background(if (selected) Lime else androidx.compose.ui.graphics.Color.Transparent)
                    .clickable { onSelect(idx) }
                    .padding(vertical = 10.dp),
                horizontalArrangement = Arrangement.Center,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Icon(icon, null, tint = if (selected) Ink else Grey, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(6.dp))
                Text(
                    label,
                    color = if (selected) Ink else Grey,
                    fontWeight = FontWeight.SemiBold,
                    fontSize = 14.sp
                )
            }
        }
    }
}

@SuppressLint("MissingPermission")
@Composable
private fun Devices(app: MainActivity) {
    val pad = app.pad
    val wifi = app.wifi
    var selectedTab by remember {
        mutableIntStateOf(
            if (pad.active != null || pad.pending != null || pad.bonding != null) 1 else 0
        )
    }
    var manualIp by remember { mutableStateOf(false) }
    var ipInput by remember { mutableStateOf("") }
    var pinInput by remember(wifi.pinRequired) { mutableStateOf("") }
    var showOthers by remember { mutableStateOf(false) }
    var manualBt by remember { mutableStateOf(false) }
    var btAddress by remember { mutableStateOf("") }
    DisposableEffect(wifi, pad) {
        onDispose {
            wifi.stopScan()
            pad.stopSearch()
        }
    }

    // 1. Connected & previously connected computers list
    val savedByAddr = remember(app.saved) { app.saved.associateBy { it.address } }
    val savedReal = remember(app.saved) { app.saved.filter { it.address != TEMPLATE } }
    val btByAddr = (pad.connected + pad.paired).associateBy { it.address }
    val discoveredWifiById = wifi.discovered.associateBy { it.id }

    data class KnownDevice(
        val id: String,
        val name: String,
        val isWifi: Boolean,
        val active: Boolean,
        val detail: String,
        val sortRank: Int,
        val onClick: () -> Unit
    )

    val knownDevices = buildList {
        val seen = mutableSetOf<String>()

        // Active Wi-Fi device first
        wifi.active?.let { aw ->
            seen.add(aw.id)
            val label = savedByAddr[aw.id]?.displayName() ?: aw.name
            add(
                KnownDevice(
                    id = aw.id,
                    name = label,
                    isWifi = true,
                    active = true,
                    detail = "${tr(R.string.wifi_active_detail)} · ${aw.os} · ${aw.host}",
                    sortRank = 0,
                    onClick = { wifi.disconnect() }
                )
            )
        }

        // Active / connected / paired Bluetooth computers
        val btDevices = (pad.connected + pad.paired).distinctBy { it.address }
            .filter { showOthers || it in pad.connected || it.address in savedByAddr || pad.isComputer(it) }
        for (device in btDevices) {
            if (!seen.add(device.address)) continue
            val current = device == pad.active
            val label = savedByAddr[device.address]?.displayName() ?: device.name ?: tr(R.string.unnamed)
            val status = when {
                current -> tr(R.string.controlling)
                device in pad.connected -> tr(R.string.switch_to_device)
                else -> tr(R.string.paired)
            }
            add(
                KnownDevice(
                    id = device.address,
                    name = label,
                    isWifi = false,
                    active = current,
                    detail = "$status · ${device.address.takeLast(5)}",
                    sortRank = when {
                        current -> 0
                        device in pad.connected -> 1
                        else -> 2
                    },
                    onClick = { if (current) pad.disconnect() else pad.connect(device) }
                )
            )
        }

        // Remaining saved history profiles (Wi-Fi or Bluetooth not currently paired/listed above)
        for (p in savedReal) {
            if (!seen.add(p.address)) continue
            val isWifi = p.address.startsWith("wifi:")
            if (isWifi) {
                val target = discoveredWifiById[p.address] ?: wifi.lastHost(p.address, p.displayName(), p.os)
                val detail = if (target != null) {
                    "${tr(R.string.wifi_reconnect_hint)} · ${p.os} · ${target.host}"
                } else {
                    "${tr(R.string.wifi_scan_to_connect)} · ${p.os}"
                }
                add(
                    KnownDevice(
                        id = p.address,
                        name = p.displayName(),
                        isWifi = true,
                        active = false,
                        detail = detail,
                        sortRank = 2,
                        onClick = {
                            if (target != null) wifi.connect(target)
                            else {
                                selectedTab = 0
                                wifi.scan()
                            }
                        }
                    )
                )
            } else {
                val btDev = btByAddr[p.address]
                val detail = if (btDev != null && pad.ready) {
                    "${tr(R.string.paired)} · ${p.os} · ${p.address.takeLast(5)}"
                } else {
                    "${tr(R.string.bt_reconnect_hint)} · ${p.os} · ${p.address.takeLast(5)}"
                }
                add(
                    KnownDevice(
                        id = p.address,
                        name = p.displayName(),
                        isWifi = false,
                        active = false,
                        detail = detail,
                        sortRank = 3,
                        onClick = {
                            if (btDev != null && pad.ready) pad.connect(btDev)
                            else {
                                selectedTab = 1
                                app.startBluetooth()
                            }
                        }
                    )
                )
            }
        }
    }.sortedBy { it.sortRank }

    Row(verticalAlignment = Alignment.CenterVertically) {
        Caption(tr(R.string.connected_devices))
        Spacer(Modifier.weight(1f))
        if (pad.ready) {
            TextButton(onClick = pad::refresh) { Text(tr(R.string.refresh)) }
        }
    }
    if (knownDevices.isEmpty()) {
        Note(tr(R.string.no_history_devices))
    } else {
        knownDevices.forEach { item ->
            DeviceRow(
                name = item.name,
                icon = when {
                    item.isWifi -> Icons.Rounded.Wifi
                    item.active -> Icons.Rounded.BluetoothConnected
                    else -> Icons.Rounded.Bluetooth
                },
                modeTag = if (item.isWifi) tr(R.string.mode_wifi) else tr(R.string.mode_bluetooth),
                detail = item.detail,
                active = item.active,
                click = item.onClick
            )
        }
    }

    HorizontalDivider(color = Hairline)

    // 2. Connection mode tabs: Wi-Fi / Bluetooth
    ModeTabs(selectedTab) { selectedTab = it }

    if (selectedTab == 0) {
        Note(tr(R.string.wifi_hint))
        Action(
            if (wifi.scanning) tr(R.string.wifi_stop_scan) else tr(R.string.wifi_scan_btn),
            Icons.Rounded.Wifi,
            tr(R.string.wifi_scan_sub)
        ) {
            if (wifi.scanning) wifi.stopScan() else wifi.scan()
        }
        if (wifi.scanning || wifi.pending != null) LinearProgressIndicator(Modifier.fillMaxWidth())
        if (wifi.pending != null) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(tr(R.string.connecting_to, wifi.pending?.name ?: ""), color = Grey, fontSize = 14.sp, modifier = Modifier.weight(1f))
                TextButton(onClick = { wifi.disconnect() }) { Text(tr(R.string.cancel_connect), color = Coral) }
            }
        }
        if (wifi.error != 0) Text(tr(wifi.error), color = Coral)
        wifi.pinRequired?.let { target ->
            Column(
                Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(16.dp))
                    .background(KeyCap)
                    .padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Text(tr(R.string.wifi_pin_title, target.name), fontWeight = FontWeight.SemiBold)
                Note(tr(R.string.wifi_pin_hint))
                OutlinedTextField(
                    pinInput,
                    onValueChange = { pinInput = it.filter(Char::isDigit).take(6) },
                    label = { Text(tr(R.string.wifi_pin_label)) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(onClick = { wifi.connect(target, pinInput) }, enabled = pinInput.length == 6) {
                        Text(tr(R.string.wifi_connect_btn))
                    }
                    TextButton(onClick = { wifi.clearPinPrompt() }) { Text(tr(R.string.close)) }
                }
            }
        }
        val wifiList = wifi.discovered.filter { it.id != wifi.active?.id }
        wifiList.forEach { host ->
            val label = savedByAddr[host.id]?.displayName() ?: host.name
            Action(label, Icons.Rounded.Computer, "${tr(R.string.mode_wifi)} · ${host.os} · ${host.host}") {
                wifi.connect(host)
            }
        }
        if (wifi.searched && !wifi.scanning && wifi.discovered.isEmpty() && wifi.active == null) {
            Note(tr(R.string.wifi_none_found))
        }
        TextButton(onClick = { manualIp = !manualIp }) {
            Text(if (manualIp) tr(R.string.collapse) else tr(R.string.wifi_manual_ip))
        }
        if (manualIp) {
            OutlinedTextField(
                ipInput,
                onValueChange = { ipInput = it.take(32) },
                label = { Text(tr(R.string.wifi_ip_label)) },
                singleLine = true,
                modifier = Modifier.fillMaxWidth()
            )
            Button(onClick = { wifi.connectByIp(ipInput) }, enabled = ipInput.isNotBlank()) {
                Text(tr(R.string.wifi_connect_btn))
            }
        }
    } else {
        Toggle(tr(R.string.bluetooth), pad.enabled) { if (it) app.startBluetooth() else pad.stop() }
        if (pad.error != 0) Text(tr(pad.error), color = Coral)
        if (!pad.available) Note(tr(R.string.no_adapter_hint))
        else if (!pad.enabled) {
            Note(tr(R.string.hid_hint))
            if (!app.allowed()) TextButton(onClick = app::settings) { Text(tr(R.string.permissions_nearby)) }
        } else if (!pad.ready) {
            LinearProgressIndicator(Modifier.fillMaxWidth())
            Note(tr(R.string.registering))
        } else {
            if (pad.pending != null) {
                LinearProgressIndicator(Modifier.fillMaxWidth())
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        tr(R.string.connecting_to, pad.pending?.name ?: pad.pending?.address),
                        color = Grey,
                        fontSize = 14.sp,
                        modifier = Modifier.weight(1f)
                    )
                    TextButton(onClick = { pad.cancelConnect() }) {
                        Text(tr(R.string.cancel_connect), color = Coral)
                    }
                }
            } else if (pad.bonding != null) {
                LinearProgressIndicator(Modifier.fillMaxWidth())
                Note(tr(R.string.pairing_with, pad.bonding?.name ?: pad.bonding?.address))
            } else {
                Action(
                    if (pad.scanning) tr(R.string.stop_search) else tr(R.string.search_nearby),
                    Icons.AutoMirrored.Rounded.BluetoothSearching,
                    tr(R.string.mac_hint)
                ) {
                    if (pad.scanning) pad.stopSearch() else app.searchComputers()
                }
            }
            if (pad.scanning) LinearProgressIndicator(Modifier.fillMaxWidth())
            if (pad.pairingHint != 0) Text(tr(pad.pairingHint), color = Lime)
            val found = pad.nearby.filter { it != pad.bonding && (showOthers || pad.isComputer(it)) }
            if (pad.searched && !pad.scanning && found.isEmpty() && pad.bonding == null &&
                pad.pairingHint == 0 && pad.active == null && pad.pending == null
            ) {
                Note(tr(R.string.none_found))
            }
            found.forEach { device ->
                Action(
                    device.name ?: device.address,
                    Icons.Rounded.Computer,
                    tr(R.string.nearby_pair, device.address.takeLast(5))
                ) { pad.pair(device) }
            }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TextButton(onClick = { pad.stopSearch(); app.discoverable() }) { Text(tr(R.string.discoverable)) }
                TextButton(onClick = { manualBt = !manualBt }) {
                    Text(if (manualBt) tr(R.string.collapse) else tr(R.string.manual_address))
                }
            }
            if (manualBt) {
                Note(tr(R.string.address_hint))
                OutlinedTextField(
                    btAddress,
                    onValueChange = { btAddress = it.take(20) },
                    label = { Text(tr(R.string.pc_address)) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
                Button(onClick = { pad.pairByAddress(btAddress) }, enabled = btAddress.isNotBlank()) {
                    Text(tr(R.string.pair_pc))
                }
            }
            Note(tr(R.string.find_phone, pad.localName ?: tr(R.string.this_phone)))
            if (showOthers || pad.paired.any { !pad.isComputer(it) } || pad.nearby.any { !pad.isComputer(it) }) {
                TextButton(onClick = { showOthers = !showOthers }) {
                    Text(if (showOthers) tr(R.string.computers_only) else tr(R.string.show_others))
                }
            }
        }
    }

    // 3. Local profile settings (kept at the bottom)
    HorizontalDivider(color = Hairline)
    Caption(tr(R.string.saved_devices, app.saved.size - 1))
    if (!app.connected) {
        app.saved.forEach { p ->
            Action(
                p.displayName(),
                if (p.address == app.selected) Icons.Rounded.Check else Icons.Rounded.Tune,
                if (p.address == TEMPLATE) tr(R.string.template_hint) else tr(R.string.edit_profile, p.os, p.address.takeLast(5))
            ) {
                app.select(p.address)
                app.page = Page.SETTINGS
            }
        }
    } else {
        Action(
            app.profile.displayName(),
            Icons.Rounded.Tune,
            tr(R.string.current_device_settings)
        ) {
            app.page = Page.SETTINGS
        }
    }
    Action(tr(R.string.import_export), Icons.Rounded.SwapVert) { app.page = Page.BACKUP }
}

@Composable
private fun Settings(app: MainActivity) {
    val p = app.profile
    val activeCount = app.pad.connected.size + if (app.wifi.active != null) 1 else 0
    Action(p.displayName(), Icons.Rounded.Computer, tr(R.string.connections, activeCount)) {
        app.page = Page.DEVICES
    }
    Action(tr(R.string.import_export), Icons.Rounded.SwapVert, tr(R.string.scope)) { app.page = Page.BACKUP }
    if (app.updater.enabled) {
        Action(
            tr(R.string.check_app_update),
            Icons.Rounded.SystemUpdate,
            "v${app.updater.currentVersionName} (${app.updater.currentVersionCode})"
        ) {
            app.updater.checkForUpdate(isManual = true)
        }
    }
    LanguagePicker(app)
    val privacyUrl = tr(R.string.privacy_url)
    val browserError = tr(R.string.privacy_error)
    Action(tr(R.string.privacy), Icons.Rounded.PrivacyTip) {
        val view = android.content.Intent(android.content.Intent.ACTION_VIEW, android.net.Uri.parse(privacyUrl))
        try {
            app.startActivity(view)
        } catch (_: android.content.ActivityNotFoundException) {
            android.widget.Toast.makeText(app, "$browserError $privacyUrl", android.widget.Toast.LENGTH_LONG).show()
        }
    }
    if (p.address != TEMPLATE) {
        Caption(tr(R.string.device_name))
        var customName by remember(p.address, p.name) { mutableStateOf(p.name) }
        val trimmed = customName.trim()
        val canSaveName = trimmed.isNotEmpty() && trimmed != p.name
        val savedToast = tr(R.string.rename_saved)
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            OutlinedTextField(
                value = customName,
                onValueChange = { v -> customName = v.filterNot { it.isISOControl() }.take(64) },
                placeholder = { Text(tr(R.string.rename_hint)) },
                singleLine = true,
                modifier = Modifier.weight(1f)
            )
            Button(
                onClick = {
                    if (app.save(p.copy(name = trimmed))) {
                        app.message(savedToast)
                    }
                },
                enabled = canSaveName
            ) {
                Text(tr(R.string.save))
            }
        }
    }
    Caption(tr(R.string.platform))
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        SystemType.entries.forEach { os ->
            FilterChip(selected = os == p.os, onClick = { app.save(p.switchTo(os)) },
                label = { Text(os.name) }, modifier = Modifier.weight(1f))
        }
    }
    var speed by remember(p.address, p.speed) { mutableFloatStateOf(p.speed.toFloat()) }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(tr(R.string.speed), Modifier.weight(1f))
        Text("${speed.toInt()}%", color = Lime)
        Spacer(Modifier.width(6.dp))
        TextButton(
            onClick = {
                speed = 100f
                app.save(p.copy(speed = 100))
            },
            enabled = speed.toInt() != 100,
            contentPadding = PaddingValues(horizontal = 8.dp, vertical = 0.dp),
            modifier = Modifier.height(32.dp)
        ) {
            Text(tr(R.string.reset), fontSize = 13.sp)
        }
    }
    Slider(speed, onValueChange = { speed = it }, valueRange = 25f..250f, steps = 44,
        onValueChangeFinished = { app.save(p.copy(speed = speed.toInt())) })
    Caption(tr(R.string.scroll_direction))
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        FilterChip(
            selected = p.natural,
            onClick = { if (!p.natural) app.save(p.copy(natural = true)) },
            label = { Text(tr(R.string.scroll_natural_option), maxLines = 1) },
            modifier = Modifier.weight(1f)
        )
        FilterChip(
            selected = !p.natural,
            onClick = { if (p.natural) app.save(p.copy(natural = false)) },
            label = { Text(tr(R.string.scroll_reverse_option), maxLines = 1) },
            modifier = Modifier.weight(1f)
        )
    }
    Note(if (p.natural) tr(R.string.scroll_natural_hint) else tr(R.string.scroll_reverse_hint))
    Caption(tr(R.string.shortcuts))
    Note(tr(R.string.shortcut_hint))
    p.keys.forEachIndexed { i, k ->
        Action("${i + 1}   ${k.displayName(i)}" + if (p.fourth == i) tr(R.string.fourth_active) else "", shortcutIcons[k.icon]?.second ?: Icons.Rounded.Keyboard, "${k.chord(p.os, LocalWords.current)}   ×${k.repeat}") {
            app.edit(i)
        }
    }
    Action(tr(R.string.gestures), Icons.Rounded.TouchApp) { app.page = Page.HELP }
    Action(tr(R.string.external_mic), Icons.Rounded.Mic) { app.micError = 0; app.page = Page.MIC }
    if (p.address != TEMPLATE && !app.connected) {
        var confirm by remember { mutableStateOf(false) }
        TextButton(onClick = { if (confirm) app.forget() else confirm = true }) {
            Text(if (confirm) tr(R.string.forget_confirm) else tr(R.string.forget), color = Coral)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun EditKey(app: MainActivity) {
    val profile = app.profile
    val index = app.keyIndex
    var k by remember { mutableStateOf(profile.keys[index]) }
    Text("${profile.displayName()}  ·  ${profile.os}", color = Grey, fontSize = 13.sp,
        maxLines = 1, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        val autoLabel = k.displayName(index)
        OutlinedTextField(autoLabel, onValueChange = { if (it.length <= 12) k = k.copy(label = it, autoLabel = false) },
            singleLine = true, label = { Text(tr(R.string.key_label)) }, modifier = Modifier.weight(1f))
        IconSelector(k, profile.os) { k = k.copy(icon = it) }
    }
    ShortcutKeyboard(k, profile.os) { k = it }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(tr(R.string.repeats), Modifier.weight(1f))
        IconButton({ k = k.copy(repeat = k.repeat - 1) }, enabled = k.repeat > 1) {
            Icon(Icons.Rounded.Remove, tr(R.string.less))
        }
        Text("${k.repeat}", color = Lime)
        IconButton({ k = k.copy(repeat = k.repeat + 1) }, enabled = k.repeat < 20) {
            Icon(Icons.Rounded.Add, tr(R.string.more))
        }
    }
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        TextButton(onClick = { k = defaults(profile.os)[index] }) { Text(tr(R.string.reset)) }
        Button(onClick = {
            val keys = profile.keys.toMutableList()
            keys[index] = k.copy(label = k.label.trim())
            app.save(profile.copy(keys = keys))
            app.page = null
        }, enabled = k.valid(profile.mac) && k.label.isNotBlank() && k.label.none { it.isISOControl() }, modifier = Modifier.fillMaxWidth()) {
            Text(tr(R.string.save_shortcut, k.repeat))
        }
    }

}

@Composable
private fun Migration(app: MainActivity, importing: Boolean) {
    val items = if (importing) app.importing else app.saved
    var address by remember { mutableStateOf<String?>(null) }
    val chosen = items.filter { address == null || it.address == address }
    if (!importing) {
        Action(tr(R.string.import_json), Icons.Rounded.FileDownload, tr(R.string.import_hint)) { app.pickFile() }
        Caption(tr(R.string.export_scope))
    } else {
        Note(tr(R.string.import_warning))
    }
    Note(tr(R.string.backup_hint))
    val templateTitle = tr(R.string.default_profile)
    fun titleFor(p: Profile) = if (p.address == TEMPLATE) templateTitle else "${p.name} · ${p.address.takeLast(5)}"
    for (item in listOf<Profile?>(null) + items) {
        Row(Modifier.fillMaxWidth().clickable { address = item?.address },
            verticalAlignment = Alignment.CenterVertically) {
            RadioButton(address == item?.address, { address = item?.address })
            Text(if (item == null) tr(R.string.all_profiles, items.size) else titleFor(item))
        }
    }
    Button(onClick = { if (importing) app.restore(chosen) else app.export(chosen) },
        modifier = Modifier.fillMaxWidth()) {
        Text(if (importing) tr(R.string.confirm_import, chosen.size) else tr(R.string.export_json))
    }
}

@Composable
private fun MicSetup(app: MainActivity) {
    if (app.micError != 0) Text(tr(app.micError), color = Coral)
    Caption(tr(R.string.mic_step_pair))
    Note(tr(R.string.mic_pair_hint))
    Caption(tr(R.string.mic_step_receiver))
    Note(tr(R.string.mic_receiver_hint))
    Caption(tr(R.string.mic_step_input))
    Note(tr(R.string.mic_input_hint))
    Note(tr(R.string.mic_stop_hint))
    Button(onClick = {
        if (!app.connected) app.startBluetooth() else { app.page = null; app.toggleMic() }
    }, modifier = Modifier.fillMaxWidth()) {
        Text(if (!app.connected) tr(R.string.connect) else if (app.mic.state == MicState.OFF) tr(R.string.enable_mic) else tr(R.string.stop_mic))
    }
    if (app.micError == R.string.allow_mic || app.micError == R.string.record_denied) TextButton(onClick = app::settings) { Text(tr(R.string.open_permissions)) }
}

@Composable
private fun GestureHelp() {
    Caption(tr(R.string.text_input))
    Note(tr(R.string.text_help))
    Caption(tr(R.string.one_finger))
    Note(tr(R.string.one_help))
    Caption(tr(R.string.two_fingers))
    Note(tr(R.string.two_help))
    Caption(tr(R.string.three_fingers))
    Note(tr(R.string.three_help))
    Caption(tr(R.string.four_fingers))
    Note(tr(R.string.four_help))
    HorizontalDivider(color = Hairline)
    Note(tr(R.string.gesture_hint))
}

@Composable
private fun ScreenshotSheet(app: MainActivity) {
    val bytes = app.screenshotBytes
    when {
        app.screenshotLoading -> {
            LinearProgressIndicator(Modifier.fillMaxWidth())
            Note(tr(R.string.screenshot_loading))
        }
        app.screenshotError != 0 -> {
            Text(tr(app.screenshotError), color = Coral)
            Button(onClick = app::captureScreenshot, modifier = Modifier.fillMaxWidth()) {
                Text(tr(R.string.screenshot_retake))
            }
        }
        bytes != null -> {
            val bitmap = remember(bytes) { BitmapFactory.decodeByteArray(bytes, 0, bytes.size)?.asImageBitmap() }
            if (bitmap != null) {
                Image(
                    bitmap = bitmap,
                    contentDescription = tr(R.string.pc_screenshot),
                    contentScale = ContentScale.Fit,
                    modifier = Modifier.fillMaxWidth().heightIn(max = 260.dp)
                        .clip(RoundedCornerShape(14.dp))
                        .background(Ink)
                        .clickable { app.screenshotFullscreen = true }
                )
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                OutlinedButton(onClick = { app.screenshotFullscreen = true }, modifier = Modifier.weight(1f)) {
                    Icon(Icons.Rounded.Fullscreen, null, Modifier.size(18.dp))
                    Spacer(Modifier.width(6.dp))
                    Text(tr(R.string.view))
                }
                Button(
                    onClick = app::saveScreenshotToGallery,
                    enabled = !app.screenshotSaving,
                    modifier = Modifier.weight(1f)
                ) {
                    Icon(Icons.Rounded.SaveAlt, null, Modifier.size(18.dp))
                    Spacer(Modifier.width(6.dp))
                    Text(tr(R.string.save))
                }
            }
            TextButton(onClick = app::captureScreenshot, modifier = Modifier.fillMaxWidth()) {
                Text(tr(R.string.screenshot_retake))
            }
        }
    }
}
