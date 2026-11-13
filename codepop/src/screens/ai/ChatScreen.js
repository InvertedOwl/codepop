// AI Chat / Complaints Page (LLD). The chatbot backend is a later sprint, so for now this is the
// Chat destination in the navigation bar with a way to reach order help.
// TODO(Sprint 3): conversation history, message field, and Send (SendChatMessage, GetChatConversation).
import React from 'react';

import Button from '../../components/Button';
import { Title } from '../../components/Card';
import { EmptyState } from '../../components/Feedback';
import Screen from '../../components/Screen';
import { useAuth } from '../../context/AuthContext';

export default function ChatScreen({ navigation }) {
  const { isSignedIn } = useAuth();
  return (
    <Screen>
      <Title>Chat</Title>
      <EmptyState
        title="Support chat is coming soon"
        message="Soon you can ask about an order, a refund, or a remake right here."
        action={
          <Button
            title={isSignedIn ? 'See my orders' : 'Find my order'}
            variant="secondary"
            onPress={() => navigation.navigate('MyOrders')}
          />
        }
      />
    </Screen>
  );
}
