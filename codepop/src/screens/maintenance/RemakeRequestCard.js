// The "Request remake" card the chat shows when the server spots a remake request. Owner: Dev E.
// Props: orderId, pickupCode (guests only), ticketId (the chat conversation), onCreated(order) with the new order.
//
// The customer says what was wrong and RequestRemake makes a free order at the same store. An order that
// hasn't started yet gets a refund offer instead.
import React, { useState } from 'react';

import * as refundsApi from '../../api/refunds';
import Button from '../../components/Button';
import { Card, Muted, SectionTitle } from '../../components/Card';
import { ErrorBanner, Notice } from '../../components/Feedback';
import TextField from '../../components/TextField';

const MAX_REASON = 500;

export default function RemakeRequestCard({ orderId, pickupCode, ticketId, onCreated }) {
  const [reason, setReason] = useState('');
  const [reasonError, setReasonError] = useState(null);
  const [error, setError] = useState(null);
  const [sending, setSending] = useState(false);
  const [refundOffered, setRefundOffered] = useState(false);

  if (refundOffered) {
    return (
      <Notice>
        Your order hasn't been made yet, so there is nothing to remake. If you don't want it anymore, ask for a refund.
      </Notice>
    );
  }

  const request = async () => {
    const text = reason.trim();
    if (!text) {
      setReasonError('Tell us what was wrong with your drink.');
      return;
    }
    setReasonError(null);
    setError(null);
    setSending(true);
    try {
      const result = await refundsApi.requestRemake(orderId, text, { pickupCode, ticketId });
      if (result.result === 'refund_offered') setRefundOffered(true);
      else onCreated(result.order);
    } catch (err) {
      setError(err);
    } finally {
      setSending(false);
    }
  };

  return (
    <Card>
      <SectionTitle>Request remake</SectionTitle>
      <Muted>We make your drinks again for free at the same store. You start the new order when you're ready.</Muted>
      <TextField
        label="What was wrong with your drink?"
        value={reason}
        onChangeText={(value) => {
          setReason(value);
          if (reasonError) setReasonError(null);
        }}
        maxLength={MAX_REASON}
        multiline
        error={reasonError}
        placeholder="For example: it was flat"
      />
      <ErrorBanner error={error} />
      <Button
        title="Request remake"
        onPress={request}
        loading={sending}
        accessibilityHint="Makes a free new order for the same drinks"
      />
    </Card>
  );
}
