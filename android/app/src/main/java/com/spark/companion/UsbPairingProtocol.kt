package com.spark.companion

/** Intentionally no auto-discovery, LAN address or cloud endpoint. */
object UsbPairingProtocol {
    const val PORT = 38177
    const val BASE_URL = "http://127.0.0.1:38177"
    private val ipv4Pattern = Regex("""^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$""")

    /**
     * Allow only USB loopback (blank / 127.0.0.1 / localhost) or private RFC-1918
     * local Wi-Fi, hotspot, or Bluetooth tether IPv4 addresses. Rejects public IPs/domains.
     */
    fun resolveBaseUrl(rawHost: String?): String {
        val cleaned = rawHost?.trim().orEmpty()
        if (cleaned.isEmpty() || cleaned.equals("localhost", ignoreCase = true) || cleaned == "127.0.0.1") {
            return BASE_URL
        }
        val match = ipv4Pattern.matchEntire(cleaned)
            ?: throw IllegalArgumentException("Enter a local IPv4 address (e.g. 192.168.1.5) or leave blank for USB.")
        val octets = match.groupValues.drop(1).map { it.toInt() }
        require(octets.all { it in 0..255 }) { "Invalid IPv4 address." }
        val isPrivate = octets[0] == 10 ||
            (octets[0] == 192 && octets[1] == 168) ||
            (octets[0] == 172 && octets[1] in 16..31)
        require(isPrivate) { "Only local Wi-Fi, hotspot, Bluetooth tether, or USB loopback addresses are allowed." }
        return "http://$cleaned:$PORT"
    }
    private val codePattern = Regex("[0-9]{8}")
    private val tokenPattern = Regex("[a-f0-9]{64}")
    private val summaryPattern = Regex(
        """^Last 7 days\n\nActivities: (\d{1,7})\nSteps: (?:\d{1,3}(?:,\d{3})*|\d{1,10})\nDistance: \d{1,8}(?:\.\d{1,2})? km\n\n(?:(?:Source apps: [a-zA-Z0-9._,\s-]+)|(?:No activity-session sources found))(?:\nShowing first 100 activities\.)?\n\nHealth Connect totals may include non-Garmin sources\.$"""
    )
    fun cleanCode(value: String): String {
        val cleaned = value.trim()
        require(codePattern.matches(cleaned)) { "Enter the eight-digit code shown on SPARK." }
        return cleaned
    }
    fun validToken(token: String): Boolean = tokenPattern.matches(token)
    fun validSummary(text: String): Boolean =
        text.length in 45..4000 && summaryPattern.matches(text) &&
        (summaryPattern.find(text)?.groupValues?.get(1)?.toIntOrNull() ?: Int.MAX_VALUE) <= 100_000
    fun validChatPrompt(prompt: String): Boolean =
        prompt.trim().length in 3..400 && prompt.length <= 400 &&
        prompt.none { it.code < 32 && it != '\n' && it != '\t' || it.code == 127 }
    fun validChatAnswer(answer: String, provider: String): Boolean =
        provider in setOf("gemini", "groq") && answer.trim().isNotEmpty() &&
        answer.length <= 2800
    fun nextSequence(previous: Int): Int {
        require(previous in 0 until 1_000_000)
        return previous + 1
    }

    val ALLOWED_PC_COMMANDS = setOf(
        "presenter:up", "presenter:down", "presenter:pause", "presenter:resume",
        "presenter:faster", "presenter:slower", "digest:latest",
        "ollama:status", "hermes:status"
    )

    fun validPcCommand(command: String): Boolean = command in ALLOWED_PC_COMMANDS

    val ALLOWED_PHONE_ACTIONS = setOf("speak", "notify", "add_note", "add_task", "sync_now")

    fun validPhoneAction(action: String, payload: String): Boolean =
        action in ALLOWED_PHONE_ACTIONS && payload.length <= 240 &&
            payload.none { it.code < 32 && it != '\n' && it != '\t' || it.code == 127 }
}
