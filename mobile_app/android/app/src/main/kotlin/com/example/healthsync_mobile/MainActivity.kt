package com.example.healthsync_mobile

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.telephony.SmsManager
import androidx.core.app.ActivityCompat
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import io.flutter.embedding.android.FlutterFragmentActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterFragmentActivity() {
    private val CHANNEL = "com.healthsync.mobile/sms"
    private val SMS_PERM_REQUEST_CODE = 1001

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)

        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, CHANNEL).setMethodCallHandler { call, result ->
            when (call.method) {
                "requestSmsPermissions" -> {
                    val permsNeeded = mutableListOf<String>()
                    if (ContextCompat.checkSelfPermission(this, Manifest.permission.SEND_SMS) != PackageManager.PERMISSION_GRANTED) {
                        permsNeeded.add(Manifest.permission.SEND_SMS)
                    }
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                        if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                            permsNeeded.add(Manifest.permission.POST_NOTIFICATIONS)
                        }
                    }
                    if (permsNeeded.isNotEmpty()) {
                        ActivityCompat.requestPermissions(this, permsNeeded.toTypedArray(), SMS_PERM_REQUEST_CODE)
                        result.success(false)
                    } else {
                        result.success(true)
                    }
                }
                "sendOtpSms" -> {
                    val phoneNumber = call.argument<String>("phone") ?: ""
                    val otpCode = call.argument<String>("otp") ?: ""
                    val message = call.argument<String>("message")
                        ?: "HealthSync: Your verification OTP is $otpCode. Valid for 5 minutes."

                    var simDispatched = false
                    var simError: String? = null

                    // 1. Dispatch real SMS via SIM card SmsManager if permission granted
                    if (ContextCompat.checkSelfPermission(this, Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED) {
                        try {
                            val smsManager: SmsManager = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                                this.getSystemService(SmsManager::class.java)
                            } else {
                                @Suppress("DEPRECATION")
                                SmsManager.getDefault()
                            }
                            smsManager.sendTextMessage(phoneNumber, null, message, null, null)
                            simDispatched = true
                        } catch (e: Exception) {
                            simError = e.message
                        }
                    } else {
                        ActivityCompat.requestPermissions(
                            this,
                            arrayOf(Manifest.permission.SEND_SMS),
                            SMS_PERM_REQUEST_CODE
                        )
                    }

                    // 2. Also post a high-priority system notification banner as instant backup
                    var notificationDispatched = false
                    try {
                        showOtpSystemNotification(otpCode, phoneNumber)
                        notificationDispatched = true
                    } catch (_: Exception) {}

                    result.success(
                        mapOf(
                            "sim_sent" to simDispatched,
                            "notification_sent" to notificationDispatched,
                            "error" to simError
                        )
                    )
                }
                else -> result.notImplemented()
            }
        }
    }

    private fun showOtpSystemNotification(otpCode: String, phoneNumber: String) {
        val channelId = "healthsync_sim_otp_channel"
        val notificationManager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                channelId,
                "HealthSync SIM OTP Verification",
                NotificationManager.IMPORTANCE_HIGH
            ).apply {
                description = "Delivers 6-digit security verification codes"
                enableVibration(true)
            }
            notificationManager.createNotificationChannel(channel)
        }

        val builder = NotificationCompat.Builder(this, channelId)
            .setSmallIcon(android.R.drawable.sym_action_chat)
            .setContentTitle("HealthSync · SIM OTP ($phoneNumber)")
            .setContentText("Your verification code is $otpCode. Valid for 5 minutes.")
            .setStyle(
                NotificationCompat.BigTextStyle()
                    .bigText("Your HealthSync 6-digit verification code is: $otpCode\nSent to $phoneNumber · Valid for 5 minutes.")
            )
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setDefaults(NotificationCompat.DEFAULT_ALL)
            .setAutoCancel(true)

        notificationManager.notify(8402, builder.build())
    }
}
