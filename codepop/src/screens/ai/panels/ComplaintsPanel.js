// Manager dashboard panel: Complaints. Owner: Dev F. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
//
// LLD Manager Dashboard "Complaints": the store's support tickets (GetSupportTickets), escalated first and then
// the longest waiting. Opening one shows the whole conversation; Resolve closes it with an optional reply to the
// customer (ResolveSupportTicket). Status is always written out in words, never shown by color alone.
import React, { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import * as chatbotApi from '../../../api/chatbot';
import Button from '../../../components/Button';
import { Muted } from '../../../components/Card';
import { ChipRow } from '../../../components/Choice';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../../components/Feedback';
import { Text } from '../../../components/Text';
import TextField from '../../../components/TextField';
import { colors, radius, spacing } from '../../../theme';
import { StoreFilter, coveredStores, useLoad, waited, when } from './shared';

const MAX_NOTES = 1000;
const VIEWS = {
  waiting: { label: 'Waiting', statuses: ['open', 'escalated'] },
  resolved: { label: 'Resolved', statuses: ['resolved'] },
};
const TYPE_LABELS = {
  complaint: 'Complaint',
  refund_request: 'Refund request',
  remake_request: 'Remake request',
  other: 'Question',
};
const STATUS_LABELS = { open: 'Open', escalated: 'Wants a person', resolved: 'Resolved' };
const SENDER_LABELS = { user: 'Customer', ai: 'Chatbot', staff: 'Staff' };

export default function ComplaintsPanel({ covers }) {
  const stores = coveredStores(covers);
  const [storeId, setStoreId] = useState(null);
  const [view, setView] = useState('waiting');
  const [openId, setOpenId] = useState(null);
  const [resolved, setResolved] = useState(null);

  const tickets = useLoad(
    () => chatbotApi.getSupportTickets({ storeId: storeId || undefined, statuses: VIEWS[view].statuses }),
    [storeId, view],
  );

  if (!stores.length) {
    return <EmptyState title="No store assigned" message="Ask an admin to assign you to a store." />;
  }
  if (tickets.loading && !tickets.data) return <Loading label="Loading complaints…" />;
  if (tickets.error && !tickets.data) return <ErrorBanner error={tickets.error} onRetry={tickets.reload} />;

  const rows = tickets.data.tickets;
  const onResolved = (ticket) => {
    setResolved(`Resolved the ${TYPE_LABELS[ticket.type].toLowerCase()} from ${ticket.username || 'a guest'}.`);
    setOpenId(null);
    tickets.reload();
  };

  return (
    <View style={styles.wrap}>
      <StoreFilter stores={stores} value={storeId} onChange={setStoreId} />
      <ChipRow options={Object.keys(VIEWS)} value={view} onChange={setView} format={(key) => VIEWS[key].label} />
      {resolved ? <Notice tone="success">{resolved}</Notice> : null}
      <ErrorBanner error={tickets.error} onRetry={tickets.reload} />

      {!rows.length ? (
        <EmptyState
          title={view === 'waiting' ? 'No complaints waiting' : 'No resolved complaints'}
          message={
            view === 'waiting'
              ? 'Low ratings and support requests from customers show up here.'
              : 'Tickets you resolve move here.'
          }
        />
      ) : (
        <View accessibilityRole="list" style={styles.list}>
          {rows.map((ticket) => (
            <TicketRow
              key={ticket.id}
              ticket={ticket}
              open={openId === ticket.id}
              onToggle={() => {
                setResolved(null);
                setOpenId(openId === ticket.id ? null : ticket.id);
              }}
              onResolved={onResolved}
            />
          ))}
        </View>
      )}
    </View>
  );
}

function summary(ticket) {
  const parts = [TYPE_LABELS[ticket.type], STATUS_LABELS[ticket.status]];
  if (ticket.ratingStars != null) parts.push(`${ticket.ratingStars} star${ticket.ratingStars === 1 ? '' : 's'}`);
  return parts.join(' · ');
}

function TicketRow({ ticket, open, onToggle, onResolved }) {
  const latest = ticket.latestMessage;
  const age = ticket.status === 'resolved' ? `Resolved ${when(ticket.resolvedAt)}` : `Waiting ${waited(ticket.createdAt)}`;
  return (
    <View style={[styles.item, ticket.status === 'escalated' && styles.escalated]}>
      <Pressable
        onPress={onToggle}
        accessibilityRole="button"
        accessibilityState={{ expanded: open }}
        accessibilityLabel={`${summary(ticket)}, from ${ticket.username || 'a guest'}. ${age}.`}
        accessibilityHint={open ? 'Hides the conversation' : 'Shows the conversation and the resolve form'}
        style={styles.header}
      >
        <View style={styles.headerRow}>
          <Text style={styles.title}>{summary(ticket)}</Text>
          <Muted>{age}</Muted>
        </View>
        <Muted>
          From {ticket.username || 'a guest'}
          {ticket.orderId ? ' · about an order' : ''}
        </Muted>
        {!open && latest ? (
          <Text style={styles.preview} numberOfLines={2}>
            {SENDER_LABELS[latest.sender]}: {latest.message}
          </Text>
        ) : null}
        <Text style={styles.toggle}>{open ? 'Hide ▲' : 'Open ▼'}</Text>
      </Pressable>
      {open ? <TicketDetail ticketId={ticket.id} onResolved={onResolved} /> : null}
    </View>
  );
}

function TicketDetail({ ticketId, onResolved }) {
  const detail = useLoad(() => chatbotApi.getSupportTicket(ticketId), [ticketId]);
  const [notes, setNotes] = useState('');
  const [state, setState] = useState({ saving: false, error: null });

  if (detail.loading && !detail.data) return <Loading label="Loading the conversation…" />;
  if (detail.error) return <ErrorBanner error={detail.error} onRetry={detail.reload} />;
  const { ticket } = detail.data;

  const resolve = async () => {
    setState({ saving: true, error: null });
    try {
      const result = await chatbotApi.resolveSupportTicket(ticket.id, notes.trim() || undefined);
      onResolved(result.ticket);
    } catch (error) {
      setState({ saving: false, error });
    }
  };

  return (
    <View style={styles.detail}>
      {ticket.messages.length ? (
        <View accessibilityRole="list" style={styles.list}>
          {ticket.messages.map((m) => (
            <View key={m.id} style={styles.message}>
              <Text style={styles.sender}>
                {SENDER_LABELS[m.sender]} · {when(m.createdAt)}
              </Text>
              <Text>{m.message}</Text>
            </View>
          ))}
        </View>
      ) : (
        <Muted>The customer didn't leave a comment.</Muted>
      )}

      {ticket.status === 'resolved' ? (
        <Muted>Resolved {when(ticket.resolvedAt)}.</Muted>
      ) : (
        <>
          <TextField
            label="Reply to the customer (optional)"
            value={notes}
            onChangeText={setNotes}
            maxLength={MAX_NOTES}
            multiline
            accessibilityHint="Sent to the customer when you resolve the ticket"
          />
          <Muted>
            {notes.length}/{MAX_NOTES} characters
          </Muted>
          {ticket.type === 'refund_request' ? (
            <Notice>Approve or deny the refund in Refund requests first. Reviewing it closes the request.</Notice>
          ) : null}
          <ErrorBanner error={state.error} />
          <Button title="Resolve" onPress={resolve} loading={state.saving} style={styles.resolve} />
        </>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  list: { gap: spacing.sm },
  item: {
    borderRadius: radius.md,
    backgroundColor: colors.surface,
    borderLeftWidth: 4,
    borderLeftColor: 'transparent',
    overflow: 'hidden',
  },
  escalated: { borderLeftColor: colors.red },
  header: { padding: spacing.sm, gap: spacing.xs },
  headerRow: { flexDirection: 'row', justifyContent: 'space-between', flexWrap: 'wrap', gap: spacing.xs },
  title: { fontWeight: '700', color: colors.text },
  preview: { color: colors.text },
  toggle: { color: colors.pink, fontWeight: '700' },
  detail: { padding: spacing.sm, paddingTop: 0, gap: spacing.sm },
  message: { gap: 2 },
  sender: { fontWeight: '700', color: colors.muted, fontSize: 13 },
  resolve: { alignSelf: 'flex-start' },
});
