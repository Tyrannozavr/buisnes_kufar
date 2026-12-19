type PresenceMessage = Record<string, unknown>

let presenceSocket: WebSocket | null = null
let pingInterval: ReturnType<typeof setInterval> | null = null
let reconnectTimeout: ReturnType<typeof setTimeout> | null = null
const listeners = new Set<(message: PresenceMessage) => void>()

function buildPresenceUrl(): string | null {
	const accessToken = useCookie('access_token')
	if (!accessToken.value) return null

	const config = useRuntimeConfig()
	const base = (config.public.chatBaseUrl || config.public.apiBaseUrl)?.replace(/^http/, 'ws')
	if (!base) return null

	return `${base}/v1/chats/presence/ws?token=${accessToken.value}`
}

function scheduleReconnect(url: string) {
	if (reconnectTimeout) return
	reconnectTimeout = setTimeout(() => {
		reconnectTimeout = null
		openPresence(url)
	}, 5000)
}

export function connectChatPresence() {
	if (!import.meta.client) return

	const url = buildPresenceUrl()
	if (!url) return
	openPresence(url)
}

function openPresence(url: string) {
	if (
		presenceSocket?.readyState === WebSocket.OPEN
		|| presenceSocket?.readyState === WebSocket.CONNECTING
	) {
		return
	}

	presenceSocket = new WebSocket(url)

	presenceSocket.onopen = () => {
		if (pingInterval) clearInterval(pingInterval)
		pingInterval = setInterval(() => {
			if (presenceSocket?.readyState === WebSocket.OPEN) {
				presenceSocket.send(JSON.stringify({ type: 'ping' }))
			}
		}, 30000)
	}

	presenceSocket.onmessage = (event) => {
		try {
			const message = JSON.parse(event.data) as PresenceMessage
			listeners.forEach((handler) => handler(message))
		} catch {
			// ignore malformed payloads
		}
	}

	presenceSocket.onclose = (event) => {
		if (pingInterval) {
			clearInterval(pingInterval)
			pingInterval = null
		}
		presenceSocket = null

		if (![1000, 1008, 4401, 4403].includes(event.code)) {
			scheduleReconnect(url)
		}
	}

	presenceSocket.onerror = () => {
		presenceSocket?.close()
	}
}

export function disconnectChatPresence() {
	if (reconnectTimeout) {
		clearTimeout(reconnectTimeout)
		reconnectTimeout = null
	}
	if (pingInterval) {
		clearInterval(pingInterval)
		pingInterval = null
	}
	if (presenceSocket) {
		presenceSocket.onclose = null
		presenceSocket.close()
		presenceSocket = null
	}
}

export function onChatPresenceMessage(handler: (message: PresenceMessage) => void) {
	listeners.add(handler)
	return () => listeners.delete(handler)
}
