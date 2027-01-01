package com.behno.vpn

import android.content.Context
import android.graphics.*
import android.util.AttributeSet
import android.view.View
import kotlin.math.*

/** Draw the dial around the power button at the actual screen density. */
class SignalHalo(context: Context, attrs: AttributeSet?) : View(context, attrs) {
    private val ink = Paint(Paint.ANTI_ALIAS_FLAG)
    private val dp = resources.displayMetrics.density
    private var lastStatus: VpnState.Status? = null
    private var glow: RadialGradient? = null
    override fun onDraw(canvas: Canvas) {
        val state = VpnState.status
        val accent = when (state) {
            VpnState.Status.CONNECTED -> 0xFF46F1BD.toInt()
            VpnState.Status.CONNECTING -> 0xFFFFC56B.toInt()
            VpnState.Status.ERROR -> 0xFFFF8277.toInt()
            else -> 0xFF7CB6FF.toInt()
        }
        canvas.translate(width / 2f, height / 2f)
        canvas.scale(dp, dp)
        if (lastStatus != state) {
            glow = RadialGradient(0f, 0f, 110f, (accent and 0xffffff) or 0x60000000,
                accent and 0xffffff, Shader.TileMode.CLAMP)
            lastStatus = state
        }
        ink.style = Paint.Style.FILL
        ink.shader = glow
        ink.alpha = 255
        canvas.drawCircle(0f, 0f, 110f, ink)
        ink.shader = null
        ink.color = accent
        for (i in 0..22) {
            val x = 98f + 6f * i
            for (j in -10..10) {
                val h = 1.5 + 7.5 * abs(sin(i * .35) * cos(i * .14))
                if (abs(j) > h) continue
                ink.alpha = (145 - 5 * i - 6 * abs(j)).coerceAtLeast(10)
                canvas.drawCircle(x, j * 6f, 1.2f, ink)
                canvas.drawCircle(-x, j * 6f, 1.2f, ink)
            }
        }
        ink.style = Paint.Style.STROKE
        ink.strokeWidth = 1f
        ink.alpha = 90
        canvas.drawCircle(0f, 0f, 66f, ink)
        ink.alpha = 38
        canvas.drawCircle(0f, 0f, 88f, ink)
        ink.strokeCap = Paint.Cap.ROUND
        for (i in 0 until 60) {
            ink.alpha = if (state == VpnState.Status.CONNECTED || i % 5 == 0) 220 else 92
            ink.strokeWidth = if (i % 5 == 0) 2f else 1.2f
            canvas.drawLine(0f, -75f, 0f, if (i % 5 == 0) -82f else -78f, ink)
            canvas.rotate(6f)
        }
    }
}
