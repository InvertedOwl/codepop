// AI Chat / Complaints Page (LLD). Owner: Dev F.
// Route params (all optional): { orderId, pickupCode } to talk about an order (guests need both; Order Details
// passes them from "Get help"), and { ticketId } to open a conversation.
//
// Signed-in customers see their conversations and can start a new one. A conversation shows its history, a
// message field and Send. Blank messages are rejected, a sending and "assistant is answering" state is shown, and
// a message that fails to send stays on screen with Retry. Refund and remake suggestions come from the server's
// reading of the message, never from the chatbot's words, and are never shown as a completed refund.
import { useFocusEffect } from '@react-navigation/native';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';

import * as chatbotApi from '../../api/chatbot';
import Button from '../../components/Button';
import { Card, Muted, Title } from '../../components/Card';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../components/Feedback';
import Screen from '../../components/Screen';
import { Text } from '../../components/Text';
import TextField from '../../components/TextField';
import { useAuth } from '../../context/AuthContext';
import { colors, radius, spacing } from '../../theme';
import RefundRequestCard from '../maintenance/RefundRequestCard';
import RemakeRequestCard from '../maintenance/RemakeRequestCard';

const MAX_LENGTH = 1000;
const POLL_MS = 2000; // while waiting for the chatbot's reply
const STILL_WORKING_MS = 2000; // work plan: say "still working" after 2 seconds
const GIVE_UP_MS = 30000;
const REFRESH_MS = 15000; // pick up staff replies while a conversation is open

const STATUS_TEXT = {
  open: 'Open',
  escalated: 'A staff member will reply here',
  resolved: 'Closed',
};
const TYPE_TEXT = { complaint: 'Complaint', refund_request: 'Refund request', remake_request: 'Remake request', other: 'Question' };
// LLD status wording: a request is never shown as a completed refund before it is one.
const REFUND_TEXT = {
  requested: 'Refund request submitted · Awaiting review',
  approved: 'Refund approved · Being processed',
  completed: 'Refund completed',
  denied: 'Refund not approved',
};

export default function ChatScreen({ navigation, route }) {
  const { isSignedIn } = useAuth();
  const params = route?.params || {};
  const orderAccess = params.orderId ? { orderId: params.orderId, pickupCode: params.pickupCode } : null;
  const [open, setOpen] = useState(params.ticketId ? { ticketId: params.ticketId } : null);

  useEffect(() => {
    if (params.ticketId) setOpen({ ticketId: params.ticketId });
  }, [params.ticketId]);

  if (!isSignedIn && !orderAccess) {
    return (
      <Screen>
        <Title>Chat</Title>
        <EmptyState
          title="Chat about an order"
          message="Open your order and press Get help to chat with us about it. Sign in to ask about anything else."
          action={<Button title="Find my order" variant="secondary" onPress={() => navigation.navigate('MyOrders')} />}
        />
      </Screen>
    );
  }

  if (open) {
    return (
      <Conversation
        key={open.ticketId || 'new'}
        ticketId={open.ticketId}
        orderAccess={orderAccess}
        isSignedIn={isSignedIn}
        onBack={() => setOpen(null)}
        navigation={navigation}
      />
    );
  }
  return <ConversationList orderAccess={orderAccess} onOpen={setOpen} navigation={navigation} />;
}

function ConversationList({ orderAccess, onOpen, navigation }) {
  const [state, setState] = useState({ loading: true, tickets: null, error: null });
  const load = useCallback(async () => {
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      const { tickets } = await chatbotApi.getChatConversation(orderAccess || {});
      setState({ loading: false, tickets, error: null });
    } catch (error) {
      setState((s) => ({ ...s, loading: false, error }));
    }
  }, [orderAccess?.orderId, orderAccess?.pickupCode]); // eslint-disable-line react-hooks/exhaustive-deps

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load]),
  );

  const tickets = (state.tickets || []).filter((t) => !orderAccess || t.orderId === orderAccess.orderId);
  return (
    <Screen onRefresh={load} refreshing={false}>
      <Title>Chat</Title>
      {orderAccess ? <OrderReference orderAccess={orderAccess} navigation={navigation} /> : null}
      <Button
        title={orderAccess ? 'New conversation about this order' : 'New conversation'}
        onPress={() => onOpen({ ticketId: null })}
      />
      {state.loading && !state.tickets ? <Loading label="Loading your conversations…" /> : null}
      <ErrorBanner error={state.error} onRetry={load} />
      {state.tickets && !tickets.length ? (
        <EmptyState
          title="No conversations yet"
          message="Ask about an order, a refund, or a remake. A person can join if you ask for one."
        />
      ) : null}
      {tickets.length ? (
        <View accessibilityRole="list" style={styles.list}>
          {tickets.map((t) => (
            <Pressable
              key={t.id}
              onPress={() => onOpen({ ticketId: t.id })}
              accessibilityRole="button"
              accessibilityLabel={`${TYPE_TEXT[t.type]}, ${STATUS_TEXT[t.status]}. ${
                t.latestMessage ? `${t.latestMessage.senderLabel}: ${t.latestMessage.message}` : ''
              }`}
              style={({ pressed }) => [styles.row, pressed && styles.pressed]}
            >
              <View style={styles.rowHeader}>
                <Text style={styles.strong}>{TYPE_TEXT[t.type]}</Text>
                <Muted>{STATUS_TEXT[t.status]}</Muted>
              </View>
              {t.refundStatus ? <Text style={styles.refund}>{REFUND_TEXT[t.refundStatus] || t.refundStatus}</Text> : null}
              {t.latestMessage ? (
                <Text numberOfLines={2}>
                  {t.latestMessage.senderLabel}: {t.latestMessage.message}
                </Text>
              ) : null}
              <Muted>{when(t.latestMessage?.createdAt || t.createdAt)}</Muted>
            </Pressable>
          ))}
        </View>
      ) : null}
    </Screen>
  );
}

function OrderReference({ orderAccess, navigation }) {
  return (
    <Card style={styles.orderCard}>
      <Text style={styles.strong}>About your order</Text>
      <Button
        title="Open order details"
        variant="link"
        onPress={() => navigation.navigate('OrderDetail', orderAccess)}
        style={styles.alignStart}
      />
    </Card>
  );
}

// `ticketId` is null for a new conversation; once the first message is sent the conversation keeps its own id
// (ticketRef), so the screen is not rebuilt mid-reply.
function Conversation({ ticketId, orderAccess, isSignedIn, onBack, navigation }) {
  const [ticket, setTicket] = useState(null);
  const [messages, setMessages] = useState([]); // server messages plus local { localId, status } entries
  const [loadError, setLoadError] = useState(null);
  const [loading, setLoading] = useState(Boolean(ticketId));
  const [draft, setDraft] = useState('');
  const [draftError, setDraftError] = useState(null);
  const [waiting, setWaiting] = useState(null); // { since, sentId } while the chatbot answers
  const [stillWorking, setStillWorking] = useState(false);
  const [suggested, setSuggested] = useState(null);
  const ticketRef = useRef(ticketId);
  const scrollRef = useRef(null);
  const access = orderAccess || {};

  const fetchConversation = useCallback(
    async (id) => {
      const { ticket: t } = await chatbotApi.getChatConversation({ ticketId: id, ...access });
      setTicket(t);
      setMessages((current) => [...t.messages, ...current.filter((m) => m.localId && m.status === 'failed')]);
      return t;
    },
    [access.orderId, access.pickupCode], // eslint-disable-line react-hooks/exhaustive-deps
  );

  useEffect(() => {
    if (!ticketId) return;
    setLoading(true);
    fetchConversation(ticketId)
      .catch(setLoadError)
      .finally(() => setLoading(false));
  }, [ticketId, fetchConversation]);

  // While the chatbot answers: show "still working" after 2 s and poll until its reply arrives.
  useEffect(() => {
    if (!waiting) return undefined;
    setStillWorking(false);
    const working = setTimeout(() => setStillWorking(true), STILL_WORKING_MS);
    const poll = setInterval(async () => {
      try {
        const t = await fetchConversation(ticketRef.current);
        const sentIndex = t.messages.findIndex((m) => m.id === waiting.sentId);
        if (t.messages.slice(sentIndex + 1).some((m) => m.sender !== 'user') || Date.now() - waiting.since > GIVE_UP_MS) {
          setWaiting(null);
        }
      } catch {
        // keep waiting; the next poll retries
      }
    }, POLL_MS);
    return () => {
      clearTimeout(working);
      clearInterval(poll);
    };
  }, [waiting, fetchConversation]);

  // Pick up staff replies while the conversation stays open.
  useEffect(() => {
    if (!ticketRef.current || waiting || ticket?.status === 'resolved') return undefined;
    const timer = setInterval(() => fetchConversation(ticketRef.current).catch(() => {}), REFRESH_MS);
    return () => clearInterval(timer);
  }, [ticket?.status, waiting, fetchConversation]);

  const send = async (text, retryOf) => {
    const message = (text ?? draft).trim();
    if (!message) {
      setDraftError('Type a message first.');
      return;
    }
    setDraftError(null);
    const localId = retryOf || `local-${Date.now()}`;
    const local = { localId, sender: 'user', senderLabel: 'You', message, status: 'sending' };
    setMessages((current) => [...current.filter((m) => m.localId !== localId), local]);
    if (!retryOf) setDraft('');
    try {
      // A new conversation names its order; continuing one, only a guest repeats the order to prove access.
      const startingNew = !ticketRef.current;
      const result = await chatbotApi.sendChatMessage(message, {
        ticketId: ticketRef.current || undefined,
        ...(startingNew || !isSignedIn ? access : {}),
      });
      ticketRef.current = result.ticket.id;
      setTicket((t) => ({ ...(t || {}), ...result.ticket, messages: undefined }));
      setSuggested(result.suggestedAction);
      setMessages((current) => [
        ...current.filter((m) => m.localId !== localId),
        result.message,
        ...(result.reply ? [result.reply] : []),
      ]);
      if (result.replyPending) setWaiting({ since: Date.now(), sentId: result.message.id });
    } catch (error) {
      setMessages((current) =>
        current.map((m) => (m.localId === localId ? { ...m, status: 'failed', error: error.message } : m)),
      );
    }
  };

  const closed = ticket?.status === 'resolved';
  const footer = closed ? (
    <Muted>This conversation is closed. Start a new one if you still need help.</Muted>
  ) : (
    <View style={styles.composer}>
      <View style={styles.grow}>
        <TextField
          label="Message"
          value={draft}
          onChangeText={(value) => {
            setDraft(value);
            if (draftError) setDraftError(null);
          }}
          maxLength={MAX_LENGTH}
          multiline
          error={draftError}
          placeholder="Ask about an order, a refund, or a remake"
        />
      </View>
      <Button title="Send" onPress={() => send()} disabled={!draft.trim()} accessibilityHint="Sends your message" />
    </View>
  );

  // The conversation scrolls itself, so new messages and replies come into view (on a phone the latest message
  // would otherwise land below the screen, under the message box).
  return (
    <Screen footer={footer} scroll={false}>
      <ScrollView
        ref={scrollRef}
        style={styles.grow}
        contentContainerStyle={styles.thread}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
        onContentSizeChange={() => scrollRef.current?.scrollToEnd({ animated: true })}
      >
      <Button title="‹ All conversations" variant="link" onPress={onBack} style={styles.alignStart} />
      <Title>{ticket ? TYPE_TEXT[ticket.type] : 'New conversation'}</Title>
      {orderAccess || ticket?.orderId ? (
        <OrderReference orderAccess={orderAccess || { orderId: ticket.orderId }} navigation={navigation} />
      ) : null}
      {ticket ? <Muted>Status: {STATUS_TEXT[ticket.status]}</Muted> : null}
      {ticket?.refundStatus ? <Notice>{REFUND_TEXT[ticket.refundStatus] || ticket.refundStatus}</Notice> : null}
      {loading ? <Loading label="Loading the conversation…" /> : null}
      <ErrorBanner error={loadError} onRetry={() => fetchConversation(ticketRef.current).catch(setLoadError)} />

      {!loading && !messages.length ? (
        <Muted>
          Hi! I'm the CodePop assistant. Ask me anything about your drinks or an order. Type "person" any time to reach a
          staff member.
        </Muted>
      ) : null}
      <View accessibilityRole="list" style={styles.list}>
        {messages.map((m) => (
          <Bubble key={m.id || m.localId} message={m} onRetry={() => send(m.message, m.localId)} />
        ))}
      </View>
      {waiting ? (
        <Text style={styles.typing} accessibilityLiveRegion="polite">
          {stillWorking ? 'Still working on an answer…' : 'CodePop assistant is answering…'}
        </Text>
      ) : null}
      {suggested === 'refund' && !closed ? (
        <RefundRequestCard
          orderId={access.orderId || ticket?.orderId}
          pickupCode={access.pickupCode}
          ticketId={ticketRef.current}
          onRequested={() => {
            setSuggested(null);
            fetchConversation(ticketRef.current).catch(() => {});
          }}
        />
      ) : null}
      {suggested === 'remake' && !closed ? (
        <RemakeRequestCard
          orderId={access.orderId || ticket?.orderId}
          pickupCode={access.pickupCode}
          ticketId={ticketRef.current}
          onCreated={(order) => {
            setSuggested(null);
            fetchConversation(ticketRef.current).catch(() => {});
            navigation.navigate('OrderDetail', { orderId: order.id, pickupCode: order.pickupCode });
          }}
        />
      ) : null}
      </ScrollView>
    </Screen>
  );
}

function Bubble({ message, onRetry }) {
  const mine = message.sender === 'user';
  const label = message.senderLabel || (mine ? 'You' : 'CodePop assistant');
  return (
    <View
      style={[styles.bubble, mine ? styles.mine : styles.theirs, message.sender === 'staff' && styles.staff]}
      accessibilityLabel={`${label}: ${message.message}${message.status === 'failed' ? '. Not sent.' : ''}`}
    >
      <Text style={styles.sender}>
        {label}
        {message.createdAt ? ` · ${when(message.createdAt)}` : ''}
      </Text>
      <Text style={styles.messageText}>{message.message}</Text>
      {message.status === 'sending' ? <Muted>Sending…</Muted> : null}
      {message.status === 'failed' ? (
        <View style={styles.failed}>
          <Text style={styles.failedText}>Not sent. {message.error}</Text>
          <Button title="Retry" variant="link" onPress={onRetry} accessibilityLabel="Retry sending this message" />
        </View>
      ) : null}
    </View>
  );
}

function when(iso) {
  if (!iso) return '';
  return new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }).format(
    new Date(iso),
  );
}

const styles = StyleSheet.create({
  list: { gap: spacing.sm },
  row: { borderRadius: radius.md, backgroundColor: colors.surface, padding: spacing.sm, gap: spacing.xs },
  pressed: { opacity: 0.7 },
  rowHeader: { flexDirection: 'row', justifyContent: 'space-between', flexWrap: 'wrap', gap: spacing.xs },
  strong: { fontWeight: '700', color: colors.text },
  refund: { fontWeight: '700', color: colors.pinkDark },
  orderCard: { gap: spacing.xs },
  alignStart: { alignSelf: 'flex-start' },
  bubble: { maxWidth: '85%', borderRadius: radius.md, padding: spacing.sm, gap: 2 },
  mine: { alignSelf: 'flex-end', backgroundColor: '#FCE4F1' },
  theirs: { alignSelf: 'flex-start', backgroundColor: colors.surface },
  staff: { borderLeftWidth: 4, borderLeftColor: colors.lavender },
  sender: { fontWeight: '700', fontSize: 13, color: colors.muted },
  messageText: { color: colors.text },
  failed: { gap: 2 },
  failedText: { color: colors.red, fontWeight: '600' },
  typing: { color: colors.muted, fontStyle: 'italic' },
  thread: { gap: spacing.md, paddingBottom: spacing.sm },
  composer: { flexDirection: 'row', alignItems: 'flex-end', gap: spacing.sm },
  grow: { flex: 1 },
});
