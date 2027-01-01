package com.behno.vpn

import android.app.Activity
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.StatusBarManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.graphics.drawable.Icon
import android.net.VpnService
import android.os.Build
import android.os.Bundle
import android.service.quicksettings.Tile
import android.service.quicksettings.TileService
import android.widget.Toast
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat

private val active: Boolean get() = VpnState.status == VpnState.Status.CONNECTED ||
    VpnState.status == VpnState.Status.CONNECTING

internal object QuickControls {
    private const val CHANNEL = "shortcuts"
    private const val ID = 17
    fun enabled(c: Context) = c.getSharedPreferences(CHANNEL, Context.MODE_PRIVATE).getBoolean("enabled", true)
    fun toggle(c: Context, enabled: Boolean) {
        c.getSharedPreferences(CHANNEL, Context.MODE_PRIVATE).edit().putBoolean("enabled", enabled).apply()
        refresh(c)
    }
    fun intent(c: Context) = PendingIntent.getActivity(c, 17,
        Intent(c, VpnShortcutActivity::class.java), PendingIntent.FLAG_IMMUTABLE)

    fun refresh(c: Context) {
        val manager = c.getSystemService(NotificationManager::class.java)
        if (!enabled(c) || active || ProfileStore.selectedId(c) == null || !manager.areNotificationsEnabled()) {
            manager.cancel(ID)
            return
        }
        manager.createNotificationChannel(NotificationChannel(CHANNEL, c.getString(R.string.quick_controls),
            NotificationManager.IMPORTANCE_LOW))
        val open = PendingIntent.getActivity(c, 18, Intent(c, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val n = NotificationCompat.Builder(c, CHANNEL).setSmallIcon(R.drawable.ic_stat_vpn)
            .setContentTitle(c.getString(R.string.app_name))
            .setContentText(c.getString(R.string.quick_ready))
            .setOnlyAlertOnce(true).setShowWhen(false).setContentIntent(open)
            .addAction(R.drawable.ic_power, c.getString(R.string.connect), intent(c)).build()
        manager.notify(ID, n)
    }
    fun hide(c: Context) = c.getSystemService(NotificationManager::class.java).cancel(ID)

    fun addTile(activity: Activity) {
        fun hint() = Toast.makeText(activity, R.string.tile_help, Toast.LENGTH_LONG).show()
        if (Build.VERSION.SDK_INT < 33) { hint(); return }
        activity.getSystemService(StatusBarManager::class.java).requestAddTileService(
            ComponentName(activity, VpnTileService::class.java), activity.getString(R.string.app_name),
            Icon.createWithResource(activity, R.drawable.ic_stat_vpn), activity.mainExecutor
        ) { if (it != StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ADDED &&
                it != StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ALREADY_ADDED) hint() }
    }
}

/** Not exported. Only the system tile and the app's immutable notification intent can start it. */
class VpnShortcutActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (savedInstanceState != null) return
        if (active) { finish(); return }
        val selected = ProfileStore.selectedId(this)
        if (ProfileStore.load(this).none { it.id == selected }) {
            startActivity(Intent(this, MainActivity::class.java))
            finish()
            return
        }
        val permission = VpnService.prepare(this)
        if (permission == null) connect() else startActivityForResult(permission, 1)
    }

    private fun connect() {
        if (!active) ContextCompat.startForegroundService(this,
            Intent(this, BehnoVpnService::class.java).setAction(BehnoVpnService.ACTION_CONNECT))
        finish()
    }
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == 1 && resultCode == RESULT_OK) connect() else finish()
    }
}

class VpnTileService : TileService() {
    private val update: () -> Unit = {
        qsTile?.apply {
            state = if (active) Tile.STATE_ACTIVE else Tile.STATE_INACTIVE
            label = getString(R.string.app_name)
            if (Build.VERSION.SDK_INT >= 29) subtitle = getString(when (VpnState.status) {
                VpnState.Status.CONNECTED -> R.string.status_connected
                VpnState.Status.CONNECTING -> R.string.status_connecting
                VpnState.Status.ERROR -> R.string.status_error
                else -> R.string.status_disconnected
            })
            updateTile()
        }
    }
    override fun onStartListening() { super.onStartListening(); VpnState.addListener(update) }
    override fun onStopListening() { VpnState.removeListener(update); super.onStopListening() }
    @Suppress("DEPRECATION")
    override fun onClick() {
        super.onClick()
        if (isLocked) unlockAndRun { toggle() } else toggle()
    }
    private fun toggle() {
        if (active) startService(Intent(this, BehnoVpnService::class.java).setAction(BehnoVpnService.ACTION_DISCONNECT))
        else if (Build.VERSION.SDK_INT >= 34) startActivityAndCollapse(QuickControls.intent(this))
        else startActivityAndCollapse(Intent(this, VpnShortcutActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }
}
