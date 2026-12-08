import { Routes } from '@angular/router';
import { authGuard } from './core/auth.guard';
import { ChannelsComponent } from './pages/channels/channels.component';
import { DashboardComponent } from './pages/dashboard/dashboard.component';
import { LiveSessionComponent } from './pages/live-session/live-session.component';
import { RenewRedirectComponent } from './pages/live-session/renew-redirect.component';
import { LoginComponent } from './pages/login/login.component';
import { MarketplaceComponent } from './pages/marketplace/marketplace.component';
import { PublicSubscribeComponent } from './pages/public-subscribe/public-subscribe.component';
import { RunsComponent } from './pages/runs/runs.component';
import { SubscribersComponent } from './pages/subscribers/subscribers.component';
import { WatcherFormComponent } from './pages/watcher-form/watcher-form.component';

export const routes: Routes = [
  { path: '', component: MarketplaceComponent },
  { path: 'login', component: LoginComponent },
  { path: 'subscribe/:id', component: PublicSubscribeComponent },
  { path: 'r/:code', component: RenewRedirectComponent },
  { path: 'session-renew/:id', component: LiveSessionComponent },
  { path: 'admin', component: DashboardComponent, canActivate: [authGuard] },
  { path: 'watchers/new', component: WatcherFormComponent, canActivate: [authGuard] },
  { path: 'watchers/:id/edit', component: WatcherFormComponent, canActivate: [authGuard] },
  { path: 'subscribers', component: SubscribersComponent, canActivate: [authGuard] },
  { path: 'channels', component: ChannelsComponent, canActivate: [authGuard] },
  { path: 'runs', component: RunsComponent, canActivate: [authGuard] },
  { path: '**', redirectTo: '' },
];
