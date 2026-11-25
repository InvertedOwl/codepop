// AI, Support & Notifications (Dev F).
// Screens in this module. RootNavigator registers every entry, so add new screens here, not there.
// Each entry: { name (the route name used by navigate), component, title (the header) }.
// managerPanels: this module's panels on the manager dashboard, in display order ({ key, title, component }).
import AiDrinkScreen from './AiDrinkScreen';
import ChatScreen from './ChatScreen';
import AlertsPanel from './panels/AlertsPanel';
import ComplaintsPanel from './panels/ComplaintsPanel';
import TrendsPanel from './panels/TrendsPanel';

export const screens = [
  { name: 'AiDrink', component: AiDrinkScreen, title: 'AI drink' },
  { name: 'Chat', component: ChatScreen, title: 'Chat' },
];

export const managerPanels = [
  { key: 'alerts', title: 'Alerts', component: AlertsPanel },
  { key: 'complaints', title: 'Complaints', component: ComplaintsPanel },
  { key: 'trends', title: 'Trends', component: TrendsPanel },
];
