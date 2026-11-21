// Accounts & Admin (Dev B).
// Screens in this module. RootNavigator registers every entry, so add new screens here, not there.
// Each entry: { name (the route name used by navigate), component, title (the header) }.
import AccountScreen from './AccountScreen';
import AdminDashboardScreen from './AdminDashboardScreen';
import AgreementScreen from './AgreementScreen';
import FavoritesScreen from './FavoritesScreen';
import ManagerDashboardScreen from './ManagerDashboardScreen';
import PreferencesScreen from './PreferencesScreen';
import RateOrderScreen from './RateOrderScreen';
import SignInScreen from './SignInScreen';
import SignUpScreen from './SignUpScreen';
import StaffHomeScreen from './StaffHomeScreen';
import SuperAdminDashboardScreen from './SuperAdminDashboardScreen';

export const screens = [
  { name: 'SignIn', component: SignInScreen, title: 'Sign in' },
  { name: 'SignUp', component: SignUpScreen, title: 'Create account' },
  { name: 'Agreement', component: AgreementScreen, title: 'Account agreement' },
  { name: 'Account', component: AccountScreen, title: 'Account' },
  { name: 'Preferences', component: PreferencesScreen, title: 'Preferences' },
  { name: 'Favorites', component: FavoritesScreen, title: 'Favorites' },
  // Opened from Order Details with { orderId } (Orders adds the "Rate your drinks" button).
  { name: 'RateOrder', component: RateOrderScreen, title: 'Rate your drinks' },
  { name: 'StaffHome', component: StaffHomeScreen, title: 'Staff tools' },
  { name: 'ManagerDashboard', component: ManagerDashboardScreen, title: 'Manager dashboard' },
  { name: 'AdminDashboard', component: AdminDashboardScreen, title: 'Admin dashboard' },
  { name: 'SuperAdminDashboard', component: SuperAdminDashboardScreen, title: 'Super admin' },
];
