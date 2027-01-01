package com.example.healthsync_mobile

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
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
    private val SMS_CHANNEL = "com.healthsync.mobile/sms"
    private val NOTIF_CHANNEL = "com.healthsync.mobile/notifications"
    private val PERM_REQUEST_CODE = 1001
    private val NOTIF_PERM_REQUEST_CODE = 1002

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)

        // 1. Clinical Push / Heads-Up Notification Channel (Instagram-style banner)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, NOTIF_CHANNEL).setMethodCallHandler { call, result ->
            when (call.method) {
                "requestNotificationPermission" -> {
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                        if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                            ActivityCompat.requestPermissions(
                                this,
                                arrayOf(Manifest.permission.POST_NOTIFICATIONS),
                                NOTIF_PERM_REQUEST_CODE
                            )
                            result.success(false)
                        } else {
                            result.success(true)
                        }
                    } else {
                        result.success(true)
                    }
                }
                "showClinicalNotification" -> {
                    val notifId = call.argument<Int>("id") ?: (System.currentTimeMillis() % 100000).toInt()
                    val title = call.argument<String>("title") ?: "New Doctor Recommendation"
                    val body = call.argument<String>("body") ?: "Your physician has sent new clinical advice."
                    val subText = call.argument<String>("subText") ?: "HealthSync Clinical Alert"
                    val urgency = call.argument<String>("urgency") ?: "MEDIUM"

                    try {
                        showClinicalHeadsUpNotification(notifId, title, body, subText, urgency)
                        result.success(true)
                    } catch (e: Exception) {
                        result.success(false)
                    }
                }
                else -> result.notImplemented()
            }
        }

        // 2. Legacy SMS Channel (retained for backwards compatibility)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, SMS_CHANNEL).setMethodCallHandler { call, result ->
            when (call.method) {
                "requestSmsPermissions" -> {
                    val permsNeeded = mutableListOf<String>()
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                        if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                            permsNeeded.add(Manifest.permission.POST_NOTIFICATIONS)
                        }
                    }
                    if (permsNeeded.isNotEmpty()) {
                        ActivityCompat.requestPermissions(this, permsNeeded.toTypedArray(), PERM_REQUEST_CODE)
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
                    }
                    result.success(
                        mapOf(
                            "sim_sent" to simDispatched,
                            "notification_sent" to false,
                            "error" to simError
                        )
                    )
                }
                else -> result.notImplemented()
            }
        }
    }

    private fun showClinicalHeadsUpNotification(
        notifId: Int,
        title: String,
        body: String,
        subText: String,
        urgency: String
    ) {
        val channelId = "healthsync_doctor_recommendations_v1"
        val notificationManager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                channelId,
                "Doctor Recommendations",
                NotificationManager.IMPORTANCE_HIGH
            ).apply {
                description = "Immediate heads-up alerts when your doctor sends clinical recommendations"
                enableVibration(true)
                enableLights(true)
                lockscreenVisibility = NotificationCompat.VISIBILITY_PUBLIC
            }
            notificationManager.createNotificationChannel(channel)
        }

        val launchIntent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        val pendingFlags = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        } else {
            PendingIntent.FLAG_UPDATE_CURRENT
        }
        val pendingIntent = PendingIntent.getActivity(this, notifId, launchIntent, pendingFlags)

        val accentColor = when (urgency.uppercase()) {
            "HIGH", "CRITICAL" -> 0xFFC44D4D.toInt()
            "MEDIUM", "MED" -> 0xFFE6A23C.toInt()
            else -> 0xFF2B7A8C.toInt()
        }

        val builder = NotificationCompat.Builder(this, channelId)
            .setSmallIcon(applicationInfo.icon)
            .setColor(accentColor)
            .setSubText(subText)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setCategory(NotificationCompat.CATEGORY_MESSAGE)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setDefaults(NotificationCompat.DEFAULT_ALL)
            .setAutoCancel(true)
            .setContentIntent(pendingIntent)

        notificationManager.notify(notifId, builder.build())
    }
}
