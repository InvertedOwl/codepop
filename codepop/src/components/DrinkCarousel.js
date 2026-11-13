// Home page drink carousel: loops forever, moves to the next drink every few seconds, and can be
// swiped either way. Auto-advance waits while the customer is swiping, and is off when the device
// asks for reduced motion or a screen reader is running (WCAG 2.2.2 Pause, Stop, Hide).
import { MaterialCommunityIcons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, Image, Platform, ScrollView, StyleSheet, View } from 'react-native';

import { colors, radius, shadow, spacing } from '../theme';
import { money } from '../utils/format';
import Button from './Button';
import { Text } from './Text';

const GAP = spacing.md;
const AUTO_ADVANCE_MS = 4000;
const SETTLE_MS = 150; // no scroll events for this long = the carousel has stopped moving
const OWN_SCROLL_MAX_MS = 1500; // our own scroll is over by now even if no scroll event arrived
// Summary reads base first: "Dr Pepper + Coconut + Cream".
const CATEGORY_ORDER = ['soda', 'syrup', 'cream', 'add_in'];

function cardWidthFor(width) {
  return Math.min(Math.round(width * 0.74), 320);
}

function ingredientSummary(drink) {
  return [...(drink.ingredients || [])]
    .sort((a, b) => CATEGORY_ORDER.indexOf(a.category) - CATEGORY_ORDER.indexOf(b.category))
    .map((i) => i.name)
    .join(' + ');
}

function useAutoAdvanceAllowed() {
  const [allowed, setAllowed] = useState(false);
  useEffect(() => {
    let active = true;
    const check = async () => {
      try {
        const [reduceMotion, screenReader] = await Promise.all([
          AccessibilityInfo.isReduceMotionEnabled(),
          // Browsers can't tell if a screen reader is running (react-native-web always says yes).
          Platform.OS === 'web' ? false : AccessibilityInfo.isScreenReaderEnabled(),
        ]);
        if (active) setAllowed(!reduceMotion && !screenReader);
      } catch {
        if (active) setAllowed(true);
      }
    };
    check();
    const subscriptions = ['reduceMotionChanged', 'screenReaderChanged'].map((event) =>
      AccessibilityInfo.addEventListener(event, check),
    );
    return () => {
      active = false;
      subscriptions.forEach((s) => s?.remove?.());
    };
  }, []);
  return allowed;
}

function DrinkSlide({ drink, width, onOpen, hidden }) {
  const unavailable = drink.isAvailable === false;
  return (
    <View style={[styles.card, { width }]} aria-hidden={hidden}>
      <View style={styles.imageWrap}>
        {drink.image ? (
          <Image source={drink.image} style={styles.image} accessibilityIgnoresInvertColors />
        ) : (
          <View style={styles.noImage}>
            <MaterialCommunityIcons name="cup-outline" size={64} color={colors.disabled} />
          </View>
        )}
      </View>
      <View style={styles.body}>
        <Text style={styles.name} numberOfLines={1}>
          {drink.name}
        </Text>
        <Text style={styles.ingredients} numberOfLines={1}>
          {ingredientSummary(drink)}
        </Text>
        {unavailable ? <Text style={styles.warning}>Not available at this store right now</Text> : null}
        <View style={styles.footer}>
          <Text style={styles.price}>{money(drink.basePrice)}</Text>
          <Button
            title="Details"
            accessibilityLabel={`Details for ${drink.name}`}
            onPress={() => onOpen(drink)}
            style={styles.details}
          />
        </View>
      </View>
    </View>
  );
}

// The drinks are laid out three times in a row and the customer always sits in the middle copy, so
// there's a card on both sides. When the carousel stops in an outer copy it jumps, without
// animating, to the same drink in the middle copy. The two look identical, so the jump can't be seen.
function LoopingTrack({ drinks, width, onOpen, autoAdvance }) {
  const scrollRef = useRef(null);
  const n = drinks.length;
  const loops = n > 1;
  const slides = loops ? [...drinks, ...drinks, ...drinks] : drinks;
  const cardWidth = cardWidthFor(width);
  const interval = cardWidth + GAP;
  const sidePadding = (width - cardWidth) / 2;

  const index = useRef(loops ? n : 0);
  const lastX = useRef(null); // latest scroll position reported by the ScrollView
  const placed = useRef(false);
  const dragging = useRef(false);
  const userScrolledAt = useRef(0);
  const ownScroll = useRef(false); // scroll events while true come from scrollToIndex, not the customer
  const ownScrollTimer = useRef(null);
  const settleTimer = useRef(null);

  const scrollToIndex = useCallback(
    (i, animated) => {
      index.current = i;
      ownScroll.current = true;
      clearTimeout(ownScrollTimer.current);
      ownScrollTimer.current = setTimeout(() => (ownScroll.current = false), OWN_SCROLL_MAX_MS);
      scrollRef.current?.scrollTo({ x: i * interval, animated });
    },
    [interval],
  );

  const recenter = useCallback(() => {
    if (loops && (index.current < n || index.current >= 2 * n)) scrollToIndex(n + (index.current % n), false);
  }, [loops, n, scrollToIndex]);

  // Line up on the nearest card (the web has no native snapping), then move back to the middle copy.
  const settle = useCallback(
    (x) => {
      ownScroll.current = false;
      const nearest = Math.max(0, Math.min(slides.length - 1, Math.round(x / interval)));
      index.current = nearest;
      if (Math.abs(x - nearest * interval) > 1) scrollToIndex(nearest, true);
      else recenter();
    },
    [interval, slides.length, scrollToIndex, recenter],
  );

  const scheduleSettle = (x) => {
    clearTimeout(settleTimer.current);
    settleTimer.current = setTimeout(() => {
      if (!dragging.current) settle(x);
    }, SETTLE_MS);
  };

  useEffect(
    () => () => {
      clearTimeout(settleTimer.current);
      clearTimeout(ownScrollTimer.current);
    },
    [],
  );

  useEffect(() => {
    if (!loops || !autoAdvance) return undefined;
    const timer = setInterval(() => {
      if (dragging.current || Date.now() - userScrolledAt.current < AUTO_ADVANCE_MS) return;
      // Step from where the carousel really is, in case the last animation was cut short.
      if (lastX.current != null) index.current = Math.round(lastX.current / interval);
      recenter();
      scrollToIndex(index.current + 1, true);
    }, AUTO_ADVANCE_MS);
    return () => clearInterval(timer);
  }, [loops, autoAdvance, interval, recenter, scrollToIndex]);

  return (
    <ScrollView
      ref={scrollRef}
      horizontal
      showsHorizontalScrollIndicator={false}
      contentContainerStyle={[styles.track, { paddingHorizontal: sidePadding }]}
      snapToInterval={interval}
      decelerationRate="fast"
      disableIntervalMomentum
      scrollEventThrottle={16}
      onContentSizeChange={() => {
        if (placed.current) return;
        placed.current = true;
        scrollToIndex(index.current, false);
      }}
      onScrollBeginDrag={() => {
        dragging.current = true;
        userScrolledAt.current = Date.now();
        clearTimeout(settleTimer.current);
      }}
      onScrollEndDrag={(event) => {
        dragging.current = false;
        userScrolledAt.current = Date.now();
        scheduleSettle(event.nativeEvent.contentOffset.x);
      }}
      onScroll={(event) => {
        lastX.current = event.nativeEvent.contentOffset.x;
        if (!ownScroll.current) userScrolledAt.current = Date.now();
        scheduleSettle(lastX.current);
      }}
    >
      {slides.map((drink, i) => (
        <View key={`${drink.id}:${i}`} style={i > 0 ? styles.gap : null}>
          <DrinkSlide drink={drink} width={cardWidth} onOpen={onOpen} hidden={loops && (i < n || i >= 2 * n)} />
        </View>
      ))}
    </ScrollView>
  );
}

export default function DrinkCarousel({ drinks, onOpen }) {
  const [width, setWidth] = useState(0);
  const autoAdvance = useAutoAdvanceAllowed();
  // A new list or a new width starts over at the first drink.
  const trackKey = `${width}:${drinks.map((d) => d.id).join(',')}`;
  return (
    <View style={styles.wrap} onLayout={(event) => setWidth(Math.round(event.nativeEvent.layout.width))}>
      {width > 0 ? (
        <LoopingTrack key={trackKey} drinks={drinks} width={width} onOpen={onOpen} autoAdvance={autoAdvance} />
      ) : null}
    </View>
  );
}

// Gray stand-in shown while the drinks load (LLD Home Page "States").
export function DrinkCarouselPlaceholder() {
  const [width, setWidth] = useState(0);
  return (
    <View
      style={[styles.wrap, styles.placeholderWrap]}
      onLayout={(event) => setWidth(event.nativeEvent.layout.width)}
      accessibilityLabel="Loading popular drinks"
      accessibilityLiveRegion="polite"
    >
      {width > 0 ? (
        <View style={[styles.card, styles.placeholderCard, { width: cardWidthFor(width) }]}>
          <View style={[styles.imageWrap, styles.skeletonFill]} />
          <View style={styles.body}>
            <View style={[styles.skeletonLine, { width: '60%', height: 20 }]} />
            <View style={[styles.skeletonLine, { width: '85%' }]} />
            <View style={[styles.skeletonLine, { width: '30%', height: 20, marginTop: spacing.md }]} />
          </View>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  // Bleed past the Screen's side padding so neighboring cards peek in from the edges.
  wrap: { marginHorizontal: -spacing.md },
  placeholderWrap: { alignItems: 'center' },
  placeholderCard: { marginVertical: spacing.md },
  track: { paddingVertical: spacing.md },
  gap: { marginLeft: GAP },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    ...shadow,
  },
  imageWrap: {
    aspectRatio: 4 / 3,
    backgroundColor: colors.background,
    borderTopLeftRadius: radius.lg,
    borderTopRightRadius: radius.lg,
    overflow: 'hidden',
  },
  image: { width: '100%', height: '100%', resizeMode: 'cover' },
  noImage: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  body: { padding: spacing.md, gap: spacing.xs },
  name: { fontSize: 22, fontWeight: '700', color: colors.text },
  ingredients: { fontSize: 15, color: colors.muted },
  warning: { fontSize: 14, fontWeight: '600', color: colors.red },
  footer: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.sm,
    marginTop: spacing.sm,
  },
  price: { fontSize: 22, fontWeight: '700', color: colors.text },
  details: { minHeight: 44, paddingHorizontal: spacing.lg },
  skeletonFill: { backgroundColor: colors.border },
  skeletonLine: { height: 14, borderRadius: radius.sm, backgroundColor: colors.border },
});
