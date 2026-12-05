// Manager dashboard panel: Refund requests. Owner: Dev E. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
// Handle loading, empty, and error states inside the panel. The dashboard draws the card and title.
//
// GetRefundRequests for the caller's stores, oldest first. A manager or admin approves or denies each one
// (ReviewRefund). Approving cancels the order and sends the money back. Denying needs a note for the customer.
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as refundsApi from '../../../api/refunds';
import Button from '../../../components/Button';
import { Muted, Row } from '../../../components/Card';
import { ChipRow } from '../../../components/Choice';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../../components/Feedback';
import { Text } from '../../../components/Text';
import TextField from '../../../components/TextField';
import { colors, spacing } from '../../../theme';
import { STATUS_LABELS as ORDER_STATUS_LABELS, money } from '../../../utils/format';
import { Badge, shortDate, useAutoRefresh, useLoad } from '../shared';

const MAX_NOTES = 500;
const VIEWS = { requested: 'Waiting', all: 'All' };
const REFUND_LABELS = {
  requested: 'Waiting for review',
  approved: 'Approved, being refunded',
  completed: 'Refunded',
  denied: 'Denied',
};
const REFUND_TONES = { requested: 'warn', approved: 'neutral', completed: 'good', denied: 'neutral' };

export default function RefundRequestsPanel({ covers }) {
  const [view, setView] = useState('requested');
  const [done, setDone] = useState(null);
  const list = useLoad(() => refundsApi.getRefundRequests({ status: view }), [view]);
  useAutoRefresh(list.reload);

  const storeNames = Object.fromEntries((covers?.stores || []).map((s) => [s.id, s.name]));
  const manyStores = Object.keys(storeNames).length > 1;
  const onReviewed = (message) => {
    setDone(message);
    list.reload();
  };

  let body;
  if (list.loading && !list.data) body = <Loading label="Loading refund requests…" />;
  else if (!list.data) body = null; // the error banner below says why
  else if (!list.data.requests.length) {
    body = (
      <EmptyState
        title={view === 'requested' ? 'No refunds waiting' : 'No refund requests yet'}
        message="When a customer asks for a refund in the chat, it shows up here for you to review."
      />
    );
  } else {
    body = list.data.requests.map((request) => (
      <RefundRequest
        key={request.order.id}
        request={request}
        storeName={manyStores ? storeNames[request.order.storeId] : null}
        onReviewed={onReviewed}
      />
    ));
  }

  return (
    <View style={styles.wrap}>
      <ChipRow options={Object.keys(VIEWS)} value={view} onChange={setView} format={(key) => VIEWS[key]} />
      {done ? <Notice tone="success">{done}</Notice> : null}
      <ErrorBanner error={list.error} onRetry={list.reload} />
      {body}
      <Button title="Refresh" variant="link" onPress={list.reload} loading={list.loading} />
    </View>
  );
}

// One order's refund request, with Approve and Deny while it is waiting for review.
function RefundRequest({ request, storeName, onReviewed }) {
  const { order, refunds, ticket, totalRequested } = request;
  const [notes, setNotes] = useState('');
  const [notesError, setNotesError] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(null); // 'approve' or 'deny' while the review is being saved
  const waiting = refunds.some((r) => r.status === 'requested');
  const status = waiting ? 'requested' : refunds[refunds.length - 1].status;

  const review = async (approve) => {
    const text = notes.trim();
    if (!approve && !text) {
      setNotesError('Tell the customer why the refund was not approved.');
      return;
    }
    setNotesError(null);
    setError(null);
    setBusy(approve ? 'approve' : 'deny');
    try {
      await refundsApi.reviewRefund(order.id, approve, text || undefined);
      onReviewed(
        approve
          ? `Refund approved. ${money(totalRequested)} is going back to the customer and order ${order.pickupCode} was canceled.`
          : `Refund denied. Order ${order.pickupCode} will go ahead.`,
      );
    } catch (err) {
      setError(err);
      setBusy(null);
    }
  };

  return (
    <View style={styles.request}>
      <Row>
        <Text style={styles.strong}>
          Order {order.pickupCode} · {money(totalRequested)}
        </Text>
        <Badge tone={REFUND_TONES[status]}>{REFUND_LABELS[status] || status}</Badge>
      </Row>
      {storeName ? <Muted>{storeName}</Muted> : null}
      <Muted>
        Order is {(ORDER_STATUS_LABELS[order.status] || order.status).toLowerCase()} · asked{' '}
        {shortDate(refunds[0].createdAt)}
      </Muted>
      <Text>Customer's reason: {ticket?.reason || 'No reason on file.'}</Text>

      {waiting ? (
        <View style={styles.review}>
          <TextField
            label="Message to the customer (needed to deny)"
            value={notes}
            onChangeText={(value) => {
              setNotes(value);
              if (notesError) setNotesError(null);
            }}
            maxLength={MAX_NOTES}
            multiline
            error={notesError}
          />
          <ErrorBanner error={error} />
          <Row style={styles.actions}>
            <Button
              title="Approve refund"
              onPress={() => review(true)}
              loading={busy === 'approve'}
              disabled={Boolean(busy)}
              accessibilityHint="Cancels the order and sends the money back"
            />
            <Button
              title="Deny"
              variant="secondary"
              onPress={() => review(false)}
              loading={busy === 'deny'}
              disabled={Boolean(busy)}
              accessibilityHint="The order goes ahead and the customer gets your message"
            />
          </Row>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  request: { gap: spacing.xs, paddingVertical: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border },
  strong: { fontWeight: '700', color: colors.text },
  review: { gap: spacing.sm, marginTop: spacing.xs },
  actions: { justifyContent: 'flex-start', gap: spacing.sm, flexWrap: 'wrap' },
});
