package com.behno.vpn

import android.text.InputType
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import org.json.JSONObject
import java.net.URL
import javax.net.ssl.HttpsURLConnection

internal fun AppCompatActivity.mobileLogin(onProfiles: (List<Profile>) -> Unit) {
    val prefs = getSharedPreferences("mobile", android.content.Context.MODE_PRIVATE)
    val box = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        val inset = (22 * resources.displayMetrics.density).toInt()
        setPadding(inset, inset / 2, inset, 0)
    }
    fun field(label: String, type: Int): EditText {
        val frame = com.google.android.material.textfield.TextInputLayout(this).apply {
            hint = label
            boxBackgroundMode = com.google.android.material.textfield.TextInputLayout.BOX_BACKGROUND_OUTLINE
        }
        val edit = com.google.android.material.textfield.TextInputEditText(frame.context).apply {
            inputType = type
            isSingleLine = true
            isSaveEnabled = false
            textDirection = android.view.View.TEXT_DIRECTION_LTR
        }
        frame.addView(edit)
        box.addView(frame, LinearLayout.LayoutParams(-1,-2).apply { bottomMargin = (12 * resources.displayMetrics.density).toInt() })
        return edit
    }
    val host = field("Server IP or domain", InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI)
    host.setText(prefs.getString("host", ""))
    val phone = field("Phone / شماره موبایل", InputType.TYPE_CLASS_PHONE)
    val password = field("Password / رمز عبور", InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD)
    val dialog = com.google.android.material.dialog.MaterialAlertDialogBuilder(this).setTitle(R.string.mobile_login)
        .setView(android.widget.ScrollView(this).apply { addView(box) }).setNegativeButton(android.R.string.cancel, null)
        .setPositiveButton("ورود و دریافت اتصال‌ها", null).show()
    val submit = dialog.getButton(AlertDialog.BUTTON_POSITIVE)
    submit.setOnClickListener {
        val server = host.text.toString().trim()
        if (!Regex("[a-zA-Z0-9.-]{1,253}").matches(server)) {
            host.error = "IP or domain only"
            return@setOnClickListener
        }
        val body = JSONObject().put("phone", phone.text.toString().trim())
            .put("password", password.text.toString()).toString().toByteArray()
        password.text.clear()
        submit.isEnabled = false
        Thread {
            var error = "ارتباط امن با سرور برقرار نشد"
            val result = runCatching {
                val conn = URL("https://$server:8443/api/mobile/login").openConnection() as HttpsURLConnection
                val json = try {
                    conn.instanceFollowRedirects = false
                    conn.connectTimeout = 10000
                    conn.readTimeout = 15000
                    conn.requestMethod = "POST"
                    conn.doOutput = true
                    conn.setRequestProperty("Content-Type", "application/json")
                    conn.outputStream.use { it.write(body) }
                    when (conn.responseCode) {
                        401 -> error = "شماره یا رمز اشتباه است یا حساب فعال نیست"
                        429 -> error = "کمی بعد دوباره تلاش کنید"
                        200 -> error = "پروفایل قابل استفاده پیدا نشد"
                    }
                    require(conn.responseCode == 200)
                    JSONObject(conn.inputStream.bufferedReader().use { it.readText() })
                } finally { conn.disconnect() }
                val configs = json.getJSONObject("profiles")
                listOf("vless", "wireguard", "trojan", "openvpn").mapNotNull { kind ->
                    val raw = configs.optString(kind)
                    if (raw.isBlank()) return@mapNotNull null
                    runCatching {
                        val profile = when (kind) {
                            "wireguard" -> Profile.fromWireGuardConf(raw)
                            "openvpn" -> Profile(transport="openvpn-link", server=server, wgConf=raw,
                                username=json.getString("username"), password=json.getString("vpn_password"))
                            else -> Profile.fromLink(raw)
                        }
                        profile.copy(id="mobile:$server:$kind", name="Behno-VPN • $kind")
                    }.getOrNull()
                }.also { require(it.isNotEmpty()) }
            }
            body.fill(0)
            runOnUiThread {
                if (!isFinishing && !isDestroyed && dialog.isShowing) {
                    submit.isEnabled = true
                    result.onSuccess {
                        prefs.edit().putString("host", server).apply()
                        onProfiles(it)
                        dialog.dismiss()
                    }.onFailure { Toast.makeText(this, error, Toast.LENGTH_LONG).show() }
                }
            }
        }.start()
    }
}
