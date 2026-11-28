// Orders, Pickup & Revenue (Dev C).
// Screens in this module. RootNavigator registers every entry, so add new screens here, not there.
// Each entry: { name (the route name used by navigate), component, title (the header) }.
// managerPanels: this module's panels on the manager dashboard, in display order ({ key, title, component }).
import CartScreen from './CartScreen';
import CheckoutScreen from './CheckoutScreen';
import CoolerScreen from './CoolerScreen';
import FakeCheckoutScreen from './FakeCheckoutScreen';
import HomeScreen from './HomeScreen';
import MyOrdersScreen from './MyOrdersScreen';
import OrderDetailScreen from './OrderDetailScreen';
import OrdersPanel from './panels/OrdersPanel';
import RevenuePanel from './panels/RevenuePanel';
import StorePickerScreen from './StorePickerScreen';

export const screens = [
  { name: 'Home', component: HomeScreen, title: 'CodePop' },
  { name: 'StorePicker', component: StorePickerScreen, title: 'Choose a store' },
  { name: 'Cart', component: CartScreen, title: 'Cart' },
  { name: 'Checkout', component: CheckoutScreen, title: 'Checkout' },
  { name: 'FakeCheckout', component: FakeCheckoutScreen, title: 'Test checkout' },
  { name: 'OrderDetail', component: OrderDetailScreen, title: 'Your order' },
  { name: 'MyOrders', component: MyOrdersScreen, title: 'Orders' },
  { name: 'Cooler', component: CoolerScreen, title: 'Pickup cooler' },
];

export const managerPanels = [
  { key: 'orders', title: 'Orders and coolers', component: OrdersPanel },
  { key: 'revenue', title: 'Revenue and expenses', component: RevenuePanel },
];
