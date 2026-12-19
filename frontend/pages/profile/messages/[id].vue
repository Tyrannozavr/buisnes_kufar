<script setup lang="ts">
import type { ChatParticipant } from '~/types/chat'
import { formatMoscowTime } from '~/utils/datetime'
import { isInternalAppUrl } from '~/utils/editorNavigation'
import {useChatsApi} from '~/api/chats'
import { useWebSocket } from '~/composables/useWebSocket'
import { onChatPresenceMessage } from '~/composables/useChatPresence'
import { useChatUnreadStore } from '~/stores/chatUnread'
import { getActiveChatIdFromRoute } from '~/utils/chatUnread'
import { companyAvatarUrl, onCompanyAvatarError } from '~/utils/companyAvatar'
import { chatLastMessagePreview } from '~/utils/chatPreview'
import {
	extractChatScanRefs,
	stripChatScanMarkers,
} from '~/utils/chatScanMarker'
import { chatAttachmentDisplayName } from '~/utils/chatAttachmentName'
import ChatDealScanPreview from '~/components/chat/ChatDealScanPreview.vue'
import ChatMessageAttachment from '~/components/chat/ChatMessageAttachment.vue'

// Define page meta with hideLastBreadcrumb flag
definePageMeta({
  layout: 'profile',
  title: 'Сообщения',
})

const route = useRoute()
const router = useRouter()
const chatId = parseInt(route.params.id as string)

// Получаем данные пользователя из store
const userStore = useUserStore()
const chatUnreadStore = useChatUnreadStore()

const {getChats, getChatById, getChatMessages, sendMessage, getChatFiles, getChatOnlineStatus, markChatAsRead} = useChatsApi()

// Получаем список всех чатов для боковой панели
const {data: chats, pending: chatsPending, refresh: refreshChats} = await getChats()

// Получаем информацию о текущем чате
const {data: chat, pending: chatPending} = await getChatById(chatId)

// Получаем сообщения текущего чата
const {data: messages, pending: messagesPending, refresh: refreshMessages} = await getChatMessages(chatId)

// Получаем файлы чата
const {data: files, pending: filesPending} = await getChatFiles(chatId)

// Получаем онлайн статус участников чата
const {data: onlineStatus, pending: onlineStatusPending, refresh: refreshOnlineStatus} = await getChatOnlineStatus(chatId)

const newMessage = ref('')
const showFilesModal = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)
const messageInput = ref<HTMLTextAreaElement | null>(null)
const selectedFile = ref<File | null>(null)
const isTyping = ref(false)
const typingTimeout = ref<NodeJS.Timeout | null>(null)
const messagesContainer = ref<HTMLElement | null>(null)

// WebSocket setup
const config = useRuntimeConfig()
const accessToken = useCookie('access_token')
const wsBase = (config.public.chatBaseUrl || config.public.apiBaseUrl)?.replace(/^http/, 'ws')
const wsUrl = `${wsBase}/v1/chats/${chatId}/ws?token=${accessToken.value}`

// Функция для прокрутки к последнему сообщению
const scrollToBottom = () => {
  nextTick(() => {
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
    }
  })
}

// Функция для добавления нового сообщения
const isOwnMessage = (message: { sender_company_id?: number }) =>
	message.sender_company_id?.toString() === userStore.companyId?.toString()

const myCompanyId = computed(() => Number(userStore.companyId))

const otherParticipantOf = (participants?: ChatParticipant[] | null) => {
	if (!participants?.length || !Number.isFinite(myCompanyId.value)) return null
	return participants.find(p => Number(p.company_id) !== myCompanyId.value) || null
}

const applyReadStatusToMessages = (messageIds: number[]) => {
	if (!messages.value?.length || !messageIds.length) return
	const idSet = new Set(messageIds)
	messages.value.forEach((message) => {
		if (idSet.has(message.id)) {
			message.is_read = true
		}
	})
}

const updateChatUnreadInList = (targetChatId: number, count: number) => {
	if (!chats.value) return
	const chatItem = chats.value.find((item) => item.id === targetChatId)
	if (chatItem) {
		chatItem.unread_count = count
	}
}

const markIncomingMessagesAsReadLocally = () => {
	if (!messages.value) return
	messages.value.forEach((message) => {
		if (!isOwnMessage(message) && !message.is_temp) {
			message.is_read = true
		}
	})
}

const isViewingThisChat = (): boolean => {
	if (!import.meta.client) return false
	return (
		getActiveChatIdFromRoute(route) === chatId &&
		document.visibilityState === 'visible'
	)
}

const markCurrentChatAsRead = async (): Promise<void> => {
	if (!isViewingThisChat()) return
	try {
		const result = await markChatAsRead(chatId)
		if (result?.message_ids?.length) {
			applyReadStatusToMessages(result.message_ids)
		}
		markIncomingMessagesAsReadLocally()
		updateChatUnreadInList(chatId, 0)
		chatUnreadStore.setFromChats(chats.value ?? [])
		await refreshChats()
		chatUnreadStore.setFromChats(chats.value ?? [])
	} catch (error) {
		console.error('Failed to mark chat as read:', error)
	}
}

const handleIncomingChatMessage = (message: Record<string, unknown>) => {
	if ((message as { is_temp?: boolean }).is_temp) return
	addNewMessage(message)
	if (isOwnMessage(message as { sender_company_id?: number })) return

	if (isViewingThisChat()) {
		void markCurrentChatAsRead()
		return
	}

	const current = chats.value?.find((item) => item.id === chatId)
	updateChatUnreadInList(chatId, (current?.unread_count ?? 0) + 1)
	chatUnreadStore.setFromChats(chats.value ?? [])
	void chatUnreadStore.refresh()
	void refreshChats()
}

const handleChatEvent = (message: Record<string, unknown>) => {
	if (message.chat_id !== chatId) return

	if (message.type === 'user_online' || message.type === 'user_offline') {
		refreshOnlineStatus()
		return
	}

	if (message.type === 'new_message' && message.message) {
		handleIncomingChatMessage(message.message as Record<string, unknown>)
		return
	}

	if (message.type === 'message_updated' && message.message) {
		applyMessageUpdate(message.message as Record<string, unknown>)
		return
	}

	if (message.type === 'messages_read' && Array.isArray(message.message_ids)) {
		applyReadStatusToMessages(message.message_ids as number[])
	}
}

const addNewMessage = (message: any) => {
  if (messages.value) {
    // Проверяем, нет ли уже такого сообщения
    const existingIndex = messages.value.findIndex(m => m.id === message.id)
    if (existingIndex === -1) {
      messages.value.push(message)
      scrollToBottom()
    }
  }
}

/** Фоновое дописывание file_path к уже показанному сообщению. */
const applyMessageUpdate = (message: Record<string, unknown>) => {
  if (!messages.value) return
  const id = Number(message.id)
  if (!Number.isFinite(id)) return
  const idx = messages.value.findIndex((m) => m.id === id)
  if (idx === -1) {
    addNewMessage(message)
    return
  }
  messages.value[idx] = { ...messages.value[idx], ...message }
}

const { 
  isConnected, 
  isConnecting, 
  error: wsError, 
  connect: connectWs, 
  disconnect: disconnectWs, 
  sendTyping 
} = useWebSocket(wsUrl, {
  onMessage: (message) => {
    console.log('WebSocket message received:', message)
    
    if (message.type === 'new_message') {
      if (!message.message.is_temp) {
        handleIncomingChatMessage(message.message)
      }
    } else if (message.type === 'message_updated' && message.message) {
      applyMessageUpdate(message.message)
    } else if (message.type === 'typing_indicator') {
      // Обрабатываем индикатор печати
      if (message.user_id !== userStore.companyId) {
        isTyping.value = message.is_typing
      }
    } else if (message.type === 'connection_established') {
      console.log('WebSocket connection established')
    } else if (message.type === 'user_online' || message.type === 'user_offline') {
      refreshOnlineStatus()
    } else if (message.type === 'messages_read' && Array.isArray(message.message_ids)) {
      applyReadStatusToMessages(message.message_ids as number[])
    }
  },
  onOpen: () => {
    console.log('WebSocket connected')
  },
  onClose: () => {
    console.log('WebSocket disconnected')
  },
  onError: (error) => {
    console.error('WebSocket error:', error)
  }
})

// Подключаемся к WebSocket чата при загрузке страницы
onMounted(() => {
  connectWs()

  const unsubscribePresence = onChatPresenceMessage((message) => {
    if (
      message.type === 'new_message'
      || message.type === 'messages_read'
      || message.type === 'message_updated'
    ) {
      void refreshChats()
      void chatUnreadStore.refresh()
    }
  })

  const unsubscribePresenceEvents = onChatPresenceMessage(handleChatEvent)

  scrollToBottom()

  const onlineStatusInterval = setInterval(() => {
    refreshOnlineStatus()
  }, 30000)

  onUnmounted(() => {
    unsubscribePresence()
    unsubscribePresenceEvents()
    clearInterval(onlineStatusInterval)
  })
})

// Отключаемся при уходе со страницы
onUnmounted(() => {
  disconnectWs()
  if (typingTimeout.value) {
    clearTimeout(typingTimeout.value)
  }
})

watch(
	() => messagesPending.value,
	(pending) => {
		if (!pending && isViewingThisChat()) {
			void markCurrentChatAsRead()
		}
	},
	{ immediate: true },
)

onBeforeRouteLeave(() => {
	disconnectWs()
})

watch(messages, () => {
  scrollToBottom()
}, { deep: true })

const otherParticipant = computed(() => {
  if (!chat.value) return null
  return otherParticipantOf(chat.value.participants)
})

// Проверяем, подключен ли другой участник чата
const isOtherParticipantOnline = computed(() => {
  if (!otherParticipant.value || !onlineStatus.value) return false
  
  // Ищем статус для другого участника
  const otherParticipantStatus = Object.values(onlineStatus.value.participants || {}).find(
    (participant: any) => participant.company_id === otherParticipant.value?.company_id
  ) as any
  
  return otherParticipantStatus?.is_online || false
})

const handleFileSelect = (event: Event) => {
  const input = event.target as HTMLInputElement
  if (input.files && input.files[0]) {
    selectedFile.value = input.files[0]
  }
}

const handleTyping = () => {
  // Отправляем индикатор печати
  sendTyping(true)
  
  // Сбрасываем таймер
  if (typingTimeout.value) {
    clearTimeout(typingTimeout.value)
  }
  
  // Останавливаем индикатор через 2 секунды
  typingTimeout.value = setTimeout(() => {
    sendTyping(false)
  }, 2000)
}

const resizeMessageInput = () => {
  const el = messageInput.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 160)}px`
}

const onMessageInput = () => {
  handleTyping()
  nextTick(resizeMessageInput)
}

const onMessageKeydown = (event: KeyboardEvent) => {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    void handleSendMessage()
  }
}

const handleSendMessage = async () => {
  if (!newMessage.value.trim() && !selectedFile.value) return

  try {
    // Останавливаем индикатор печати
    sendTyping(false)
    if (typingTimeout.value) {
      clearTimeout(typingTimeout.value)
    }

    // Создаем временное сообщение для немедленного отображения
    const tempMessage = {
      id: Date.now(), // Временный ID
      chat_id: chatId,
      sender_company_id: userStore.companyId,
      sender_user_id: userStore.companyId, // Предполагаем, что user_id = company_id
      content: newMessage.value,
      file_path: selectedFile.value ? selectedFile.value.name : null,
      file_name: selectedFile.value ? selectedFile.value.name : null,
      file_size: selectedFile.value ? selectedFile.value.size : null,
      file_type: selectedFile.value ? selectedFile.value.type : null,
      is_read: false,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      is_temp: true // Флаг для временного сообщения
    }

    // Добавляем временное сообщение сразу
    addNewMessage(tempMessage)

    // Очищаем поле ввода
    const messageContent = newMessage.value
    const fileToSend = selectedFile.value
    newMessage.value = ''
    selectedFile.value = null
    if (fileInput.value) {
      fileInput.value.value = ''
    }
    nextTick(() => {
      if (messageInput.value) {
        messageInput.value.style.height = 'auto'
      }
    })

    // Отправляем сообщение на сервер
    const messageResponse = await sendMessage(chatId, {
      content: messageContent,
      file: fileToSend || undefined
    })

    // Заменяем временное сообщение на реальное
    if (messages.value && messageResponse) {
      const tempIndex = messages.value.findIndex(m => m.is_temp)
      if (tempIndex !== -1) {
        messages.value[tempIndex] = { ...messageResponse, is_temp: false }
      }
    }

  } catch (error) {
    console.error('Failed to send message:', error)
    // Удаляем временное сообщение в случае ошибки
    if (messages.value) {
      const tempIndex = messages.value.findIndex(m => m.is_temp)
      if (tempIndex !== -1) {
        messages.value.splice(tempIndex, 1)
      }
    }
  }
}

const handleChatSelect = (newChatId: number) => {
  router.push(`/profile/messages/${newChatId}`)
}

const handleBackToChats = () => {
  router.push('/profile/messages')
}

/** Скан отправлен, фоновая копия в chat_files ещё не дописала file_path. */
const messageHasPendingScanCopy = (message: {
	content?: string | null
	file_path?: string | null
}) => Boolean(!message.file_path && scanRefsFromMessage(message.content).length)

const escapeHtml = (value: string) => {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;')
}

const messageTextWithoutScanMarkers = (content?: string | null) =>
  stripChatScanMarkers(content || '')

const scanRefsFromMessage = (content?: string | null) =>
  extractChatScanRefs(content || '')

/** Пока фоновая копия не дописала file_path — периодически обновляем сообщения. */
const pendingCopyPollTimer = ref<ReturnType<typeof setInterval> | null>(null)

const hasPendingScanCopies = computed(() =>
  (messages.value || []).some((m) => messageHasPendingScanCopy(m)),
)

watch(hasPendingScanCopies, (pending) => {
  if (pendingCopyPollTimer.value) {
    clearInterval(pendingCopyPollTimer.value)
    pendingCopyPollTimer.value = null
  }
  if (!pending) return
  let ticks = 0
  pendingCopyPollTimer.value = setInterval(() => {
    ticks += 1
    void refreshMessages()
    if (ticks >= 15 || !hasPendingScanCopies.value) {
      if (pendingCopyPollTimer.value) {
        clearInterval(pendingCopyPollTimer.value)
        pendingCopyPollTimer.value = null
      }
    }
  }, 1500)
}, { immediate: true })

onBeforeUnmount(() => {
  if (pendingCopyPollTimer.value) {
    clearInterval(pendingCopyPollTimer.value)
    pendingCopyPollTimer.value = null
  }
})

const formatMessageContent = (content: string, isMine: boolean) => {
  const escaped = escapeHtml(content)
  const urlRegex = /(https?:\/\/[^\s<]+)/g
  const markdownLinkRegex = /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g
  const linkClass = isMine ? 'underline text-blue-100' : 'underline text-blue-600'
  const linkTokens: string[] = []

  const linkTag = (url: string, label: string) => {
    const internal = isInternalAppUrl(url)
    const attrs = internal
      ? `href="${url}" class="${linkClass}"`
      : `href="${url}" target="_blank" rel="noopener noreferrer" class="${linkClass}"`
    return `<a ${attrs}>${label}</a>`
  }

  const replaceWithToken = (html: string) => {
    const token = `__LINK_TOKEN_${linkTokens.length}__`
    linkTokens.push(html)
    return token
  }

  const withMarkdownLinks = escaped.replace(
    markdownLinkRegex,
    (_, label: string, url: string) =>
      replaceWithToken(linkTag(url, label))
  )

  const withAutoLinks = withMarkdownLinks.replace(
      urlRegex,
      (url) =>
        replaceWithToken(linkTag(url, url))
  )

  const restoredLinks = withAutoLinks.replace(
    /__LINK_TOKEN_(\d+)__/g,
    (_, index: string) => linkTokens[Number(index)] || ''
    )

  return restoredLinks.replaceAll('\n', '<br>')
}
</script>

<template>
  <div class="flex h-[calc(100vh-16rem)] min-h-[24rem] min-w-0">
    <!-- Боковая панель с чатами - скрыта на мобильных устройствах -->
    <div class="hidden lg:flex w-80 shrink-0 border-r border-gray-200 flex-col min-h-0">
      <div class="p-4 border-b border-gray-200">
        <h2 class="text-lg font-medium text-gray-900">Сообщения</h2>
      </div>
      
      <div v-if="chatsPending" class="flex-1 flex items-center justify-center">
        <UIcon name="i-heroicons-arrow-path" class="animate-spin h-6 w-6 text-gray-500"/>
      </div>
      
      <div v-else class="flex-1 overflow-y-auto">
        <div
          v-for="chatItem in chats"
          :key="chatItem.id"
          class="p-4 border-b border-gray-100 hover:bg-gray-50 cursor-pointer transition-colors"
          :class="{ 'bg-blue-50 border-blue-200': chatItem.id === chatId }"
          @click="handleChatSelect(chatItem.id)"
        >
          <div class="flex items-center space-x-3">
            <img
              :src="companyAvatarUrl(otherParticipantOf(chatItem.participants)?.company_logo_url)"
              :alt="otherParticipantOf(chatItem.participants)?.company_name || 'Компания'"
              class="w-10 h-10 rounded-full object-cover bg-gray-100"
              @error="onCompanyAvatarError"
            />
            <div class="flex-1 min-w-0">
              <p class="font-medium text-sm truncate">
                {{ otherParticipantOf(chatItem.participants)?.company_name }}
              </p>
              <p class="text-xs text-gray-500 truncate">
                {{ chatLastMessagePreview(chatItem.last_message) }}
              </p>
            </div>
            <div v-if="(chatItem.unread_count ?? 0) > 0" class="flex-shrink-0">
              <UBadge color="primary" size="sm">
                {{ (chatItem.unread_count ?? 0) > 99 ? '99+' : chatItem.unread_count }}
              </UBadge>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Основная область чата -->
    <div class="flex-1 flex flex-col min-w-0 min-h-0">
      <!-- Заголовок чата -->
      <div v-if="chat" class="p-4 border-b border-gray-200 bg-white">
        <div class="flex items-center space-x-3">
          <!-- Кнопка "назад" только на мобильных устройствах -->
          <button
            @click="handleBackToChats"
            class="lg:hidden p-2 -ml-2 text-gray-600 hover:text-gray-800 focus:outline-none focus:ring-2 focus:ring-blue-500 rounded-lg transition-colors duration-200 disabled:opacity-50 disabled:cursor-not-allowed"
            :disabled="chatPending"
          >
            <UIcon 
              :name="chatPending ? 'i-heroicons-arrow-path' : 'i-heroicons-arrow-left'" 
              :class="chatPending ? 'animate-spin w-6 h-6' : 'w-6 h-6'" 
            />
          </button>
          
          <NuxtLink
            v-if="otherParticipant?.company_slug"
            :to="`/companies/${otherParticipant.company_slug}`"
            class="flex items-center space-x-3 flex-1"
            :class="{ 'opacity-50 pointer-events-none': chatPending }"
          >
            <img
              :src="companyAvatarUrl(otherParticipant?.company_logo_url)"
              :alt="otherParticipant?.company_name || 'Компания'"
              class="w-10 h-10 rounded-full object-cover bg-gray-100"
              @error="onCompanyAvatarError"
            />
            <div class="flex-1">
              <h3 class="font-semibold">{{ otherParticipant?.company_name }}</h3>
              <div class="flex items-center space-x-2">
                <div class="flex items-center space-x-1">
                  <div 
                    class="w-2 h-2 rounded-full"
                    :class="isOtherParticipantOnline ? 'bg-green-500' : 'bg-red-500'"
                  ></div>
                  <span class="text-xs text-gray-500">
                    {{ isOtherParticipantOnline ? 'Онлайн' : 'Офлайн' }}
                  </span>
                </div>
                <span v-if="isTyping" class="text-xs text-blue-500">
                  печатает...
                </span>
              </div>
            </div>
          </NuxtLink>
          
          <div
            v-else
            class="flex items-center space-x-3 flex-1"
            :class="{ 'opacity-50 pointer-events-none': chatPending }"
          >
            <img
              :src="companyAvatarUrl(otherParticipant?.company_logo_url)"
              :alt="otherParticipant?.company_name || 'Компания'"
              class="w-10 h-10 rounded-full object-cover bg-gray-100"
              @error="onCompanyAvatarError"
            />
            <div class="flex-1">
              <h3 class="font-semibold">{{ otherParticipant?.company_name }}</h3>
              <div class="flex items-center space-x-2">
                <div class="flex items-center space-x-1">
                  <div 
                    class="w-2 h-2 rounded-full"
                    :class="isOtherParticipantOnline ? 'bg-green-500' : 'bg-red-500'"
                  ></div>
                  <span class="text-xs text-gray-500">
                    {{ isOtherParticipantOnline ? 'Онлайн' : 'Офлайн' }}
                  </span>
                </div>
                <span v-if="isTyping" class="text-xs text-blue-500">
                  печатает...
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div v-if="chatPending || messagesPending" class="flex-1 flex items-center justify-center">
        <UIcon name="i-heroicons-arrow-path" class="animate-spin h-8 w-8 text-gray-500"/>
      </div>

      <template v-else-if="chat">
        <div ref="messagesContainer" class="flex-1 min-h-0 overflow-y-auto p-4 space-y-3">
          <div
              v-for="message in messages"
              :key="message.id"
              class="flex"
              :class="{ 'justify-end': isOwnMessage(message) }"
          >
            <div
                class="w-fit max-w-[min(85%,22rem)] sm:max-w-[min(70%,28rem)] p-3 rounded-2xl"
                :class="isOwnMessage(message) ? 'bg-blue-500 text-white' : 'bg-gray-100'"
            >
              <div
                v-if="messageTextWithoutScanMarkers(message.content)"
                class="mb-1 text-sm break-words [overflow-wrap:anywhere]"
                v-html="formatMessageContent(messageTextWithoutScanMarkers(message.content), isOwnMessage(message))"
              >
              </div>
              <ChatDealScanPreview
                v-for="scanRef in scanRefsFromMessage(message.content)"
                v-show="!message.file_path"
                :key="`${message.id}-${scanRef.documentId}`"
                :deal-id="scanRef.dealId"
                :document-id="scanRef.documentId"
                :filename="scanRef.filename"
                :is-mine="isOwnMessage(message)"
              />
              <ChatMessageAttachment
                v-if="message.file_path"
                :file-path="message.file_path"
                :file-name="message.file_name"
                :display-name="chatAttachmentDisplayName(message)"
                :file-size="message.file_size"
                :file-type="message.file_type"
                :is-mine="isOwnMessage(message)"
              />
              <p
                v-else-if="messageHasPendingScanCopy(message)"
                class="mt-1 flex items-center gap-1.5 text-xs opacity-80"
                :class="isOwnMessage(message) ? 'text-blue-100' : 'text-gray-500'"
                role="status"
              >
                <UIcon name="i-heroicons-arrow-path" class="h-3.5 w-3.5 animate-spin" />
                Копируем вложение в чат…
              </p>
              <div
                class="flex items-center gap-1 mt-1.5"
                :class="isOwnMessage(message) ? 'justify-end' : 'justify-start'"
              >
                <span
                  class="text-xs"
                  :class="isOwnMessage(message) ? 'text-blue-100' : 'text-gray-500'"
                >
                  {{ formatMoscowTime(message.created_at) }}
                </span>
                <span
                  v-if="!message.is_temp"
                  class="inline-flex"
                  :title="message.is_read ? 'Прочитано' : 'Доставлено'"
                >
                  <UIcon
                    :name="message.is_read ? 'i-lucide-check-check' : 'i-lucide-check'"
                    class="w-3.5 h-3.5"
                    :class="isOwnMessage(message)
                      ? (message.is_read ? 'text-blue-100' : 'text-blue-200')
                      : (message.is_read ? 'text-gray-500' : 'text-gray-400')"
                  />
                </span>
              </div>
            </div>
          </div>
        </div>

        <div class="border-t border-gray-200 p-3 sm:p-4 bg-white shrink-0">
          <form class="flex items-end gap-2" @submit.prevent="handleSendMessage">
            <button
                type="button"
                class="h-10 w-10 inline-flex items-center justify-center rounded-full text-gray-500 hover:bg-gray-100 hover:text-gray-700 focus:outline-none shrink-0 cursor-pointer"
                title="Прикрепить файл"
                @click="fileInput?.click()"
            >
              <UIcon name="i-heroicons-paper-clip" class="size-5"/>
            </button>
            <input
                ref="fileInput"
                type="file"
                class="hidden"
                @change="handleFileSelect"
            />
            <textarea
                ref="messageInput"
                v-model="newMessage"
                rows="1"
                placeholder="Введите сообщение..."
                class="flex-1 min-h-10 max-h-40 resize-none overflow-y-auto px-3 py-2.5 border border-gray-200 rounded-2xl focus:outline-none focus:ring-2 focus:ring-blue-500 leading-5 text-sm"
                @input="onMessageInput"
                @keydown="onMessageKeydown"
            />
            <button
                type="submit"
                class="h-10 w-10 inline-flex items-center justify-center rounded-full bg-blue-500 text-white hover:bg-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-500 shrink-0 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
                title="Отправить"
                :disabled="!newMessage.trim() && !selectedFile"
            >
              <UIcon name="i-lucide-send" class="size-5 translate-x-px -translate-y-px"/>
            </button>
          </form>
          <div v-if="selectedFile" class="mt-2 flex items-center gap-2 text-sm text-gray-600 pl-12">
            <UIcon name="i-heroicons-paper-clip" class="size-4"/>
            {{ selectedFile.name }}
            <button
                type="button"
                class="text-red-500 hover:text-red-700 cursor-pointer"
                @click="selectedFile = null"
            >
              <UIcon name="i-heroicons-x-mark" class="size-4"/>
            </button>
          </div>
        </div>
      </template>

      <div v-else class="flex-1 flex items-center justify-center">
        <p class="text-gray-500">Чат не найден</p>
      </div>
    </div>
  </div>
</template>