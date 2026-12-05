// The "Request refund" card the chat shows when the server spots a refund request. Owner: Dev E.
// Props: orderId, pickupCode (guests only), ticketId (the chat conversation), onRequested() once it is sent.
//
// The customer gives a reason and RequestRefund sends it to the store. A manager reviews every refund, so this
// never says the money is on its way. An order that is already being made gets a remake offer instead.
import React, { useState } from 'react';

import * as refundsApi from '../../api/refunds';
import Button from '../../components/Button';
import { Card, Muted, SectionTitle } from '../../components/Card';
import { ErrorBanner, Notice } from '../../components/Feedback';
import TextField from '../../components/TextField';

const MAX_REASON = 500;

export default function RefundRequestCard({ orderId, pickupCode, ticketId, onRequested }) {
  const [reason, setReason] = useState('');
  const [reasonError, setReasonError] = useState(null);
  const [error, setError] = useState(null);
  const [sending, setSending] = useState(false);
  const [remakeOffered, setRemakeOffered] = useState(false);

  if (remakeOffered) {
    return (
      <Notice>
        Your order is already being made, so it can't be refunded. If something is wrong with your drink, ask for a
        remake after you pick it up.
      </Notice>
    );
  }

  const request = async () => {
    const text = reason.trim();
    if (!text) {
      setReasonError('Tell us why you would like a refund.');
      return;
    }
    setReasonError(null);
    setError(null);
    setSending(true);
    try {
      const result = await refundsApi.requestRefund(orderId, text, { pickupCode, ticketId });
      if (result.result === 'remake_offered') setRemakeOffered(true);
      else onRequested();
    } catch (err) {
      setError(err);
    } finally {
      setSending(false);
    }
  };

  return (
    <Card>
      <SectionTitle>Request refund</SectionTitle>
      <Muted>A store manager reviews every refund. Your order is put on hold until they decide.</Muted>
      <TextField
        label="Why would you like a refund?"
        value={reason}
        onChangeText={(value) => {
          setReason(value);
          if (reasonError) setReasonError(null);
        }}
        maxLength={MAX_REASON}
        multiline
        error={reasonError}
        placeholder="For example: I ordered the wrong drink"
      />
      <ErrorBanner error={error} />
      <Button
        title="Request refund"
        onPress={request}
        loading={sending}
        accessibilityHint="Sends your request to the store"
      />
    </Card>
  );
}
