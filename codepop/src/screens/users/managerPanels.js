// The manager dashboard's panels, in display order. Each module lists its own panels in its routes.js
// (`managerPanels`), so owners never edit this file or the dashboard screen to change a panel.
import { managerPanels as ai } from '../ai/routes';
import { managerPanels as catalog } from '../catalog/routes';
import { managerPanels as maintenance } from '../maintenance/routes';
import { managerPanels as orders } from '../orders/routes';

export default [...orders, ...catalog, ...maintenance, ...ai];
