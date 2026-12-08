import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  CheckRun,
  MarketplaceItem,
  ModuleDescriptor,
  NotificationChannel,
  NotifierDescriptor,
  PublicWatcherInfo,
  Subscriber,
  Watcher,
  WatcherPayload,
  WatcherSubscription,
} from './models';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = '/api';

  getModules(): Observable<ModuleDescriptor[]> {
    return this.http.get<ModuleDescriptor[]>(`${this.baseUrl}/modules`);
  }

  getNotifiers(): Observable<NotifierDescriptor[]> {
    return this.http.get<NotifierDescriptor[]>(`${this.baseUrl}/notifiers`);
  }

  getWatchers(): Observable<Watcher[]> {
    return this.http.get<Watcher[]>(`${this.baseUrl}/watchers`);
  }

  getWatcher(id: number): Observable<Watcher> {
    return this.http.get<Watcher>(`${this.baseUrl}/watchers/${id}`);
  }

  createWatcher(payload: WatcherPayload): Observable<Watcher> {
    return this.http.post<Watcher>(`${this.baseUrl}/watchers`, payload);
  }

  updateWatcher(id: number, payload: WatcherPayload): Observable<Watcher> {
    return this.http.put<Watcher>(`${this.baseUrl}/watchers/${id}`, payload);
  }

  deleteWatcher(id: number): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/watchers/${id}`);
  }

  toggleWatcher(id: number): Observable<Watcher> {
    return this.http.post<Watcher>(`${this.baseUrl}/watchers/${id}/toggle`, {});
  }

  runWatcherNow(id: number): Observable<CheckRun> {
    return this.http.post<CheckRun>(`${this.baseUrl}/watchers/${id}/run`, {});
  }

  updateWatcherSession(id: number, sessionData: Record<string, unknown>): Observable<Watcher> {
    return this.http.put<Watcher>(`${this.baseUrl}/watchers/${id}/session`, {
      session_data: sessionData,
    });
  }

  getRenewLink(id: number): Observable<{ url: string; token: string }> {
    return this.http.get<{ url: string; token: string }>(
      `${this.baseUrl}/watchers/${id}/renew-link`
    );
  }

  getChannels(): Observable<NotificationChannel[]> {
    return this.http.get<NotificationChannel[]>(`${this.baseUrl}/channels`);
  }

  createChannel(payload: {
    name: string;
    channel_type: string;
    config: Record<string, unknown>;
    is_active: boolean;
  }): Observable<NotificationChannel> {
    return this.http.post<NotificationChannel>(`${this.baseUrl}/channels`, payload);
  }

  updateChannel(
    id: number,
    payload: {
      name: string;
      config: Record<string, unknown>;
      is_active: boolean;
    }
  ): Observable<NotificationChannel> {
    return this.http.put<NotificationChannel>(`${this.baseUrl}/channels/${id}`, payload);
  }

  deleteChannel(id: number): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/channels/${id}`);
  }

  testChannel(id: number): Observable<{ status: string }> {
    return this.http.post<{ status: string }>(`${this.baseUrl}/channels/${id}/test`, {});
  }

  getWhatsappBridgeStatus(): Observable<{
    connected: boolean;
    device_id: string;
    devices: unknown[];
  }> {
    return this.http.get<{
      connected: boolean;
      device_id: string;
      devices: unknown[];
    }>(`${this.baseUrl}/whatsapp/bridge/status`);
  }

  generateWhatsappQr(): Observable<{
    already_connected: boolean;
    device_id: string;
    qr_data_url: string | null;
    qr_duration: number;
  }> {
    return this.http.post<{
      already_connected: boolean;
      device_id: string;
      qr_data_url: string | null;
      qr_duration: number;
    }>(`${this.baseUrl}/whatsapp/bridge/qr`, {});
  }

  getRuns(watcherId?: number, limit = 50): Observable<CheckRun[]> {
    let params = new HttpParams().set('limit', limit);
    if (watcherId !== undefined) {
      params = params.set('watcher_id', watcherId);
    }
    return this.http.get<CheckRun[]>(`${this.baseUrl}/runs`, { params });
  }

  getSubscribers(): Observable<Subscriber[]> {
    return this.http.get<Subscriber[]>(`${this.baseUrl}/subscribers`);
  }

  createSubscriber(payload: {
    name: string;
    phone: string;
    email?: string | null;
    is_active?: boolean;
  }): Observable<Subscriber> {
    return this.http.post<Subscriber>(`${this.baseUrl}/subscribers`, payload);
  }

  deleteSubscriber(id: number): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/subscribers/${id}`);
  }

  getWatcherSubscriptions(watcherId: number): Observable<WatcherSubscription[]> {
    return this.http.get<WatcherSubscription[]>(
      `${this.baseUrl}/watchers/${watcherId}/subscriptions`
    );
  }

  addWatcherSubscription(
    watcherId: number,
    payload: {
      subscriber_id: number;
      target_date?: string | null;
      preferred_posts?: string | null;
      is_active?: boolean;
    }
  ): Observable<WatcherSubscription> {
    return this.http.post<WatcherSubscription>(
      `${this.baseUrl}/watchers/${watcherId}/subscriptions`,
      payload
    );
  }

  deleteWatcherSubscription(watcherId: number, subscriptionId: number): Observable<void> {
    return this.http.delete<void>(
      `${this.baseUrl}/watchers/${watcherId}/subscriptions/${subscriptionId}`
    );
  }

  getPublicMarketplace(): Observable<MarketplaceItem[]> {
    return this.http.get<MarketplaceItem[]>(`${this.baseUrl}/public/marketplace`);
  }

  seedMetroWatchers(): Observable<Watcher[]> {
    return this.http.post<Watcher[]>(`${this.baseUrl}/watchers/seed-metro`, {});
  }

  getPublicWatcherInfo(watcherId: number): Observable<PublicWatcherInfo> {
    return this.http.get<PublicWatcherInfo>(`${this.baseUrl}/public/watchers/${watcherId}`);
  }

  publicSubscribe(
    watcherId: number,
    payload: {
      name: string;
      phone: string;
      email?: string | null;
      target_date?: string | null;
      preferred_posts?: string | null;
    }
  ): Observable<WatcherSubscription> {
    return this.http.post<WatcherSubscription>(
      `${this.baseUrl}/public/watchers/${watcherId}/subscribe`,
      payload
    );
  }
}
