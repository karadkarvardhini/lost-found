import { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { LocateFixed, Search, Loader2 } from 'lucide-react';

const DEFAULT_CENTER = [28.6139, 77.209]; // Fallback center before user picks or locates

function createPinIcon() {
  return L.divIcon({
    className: 'custom-detective-pin',
    html: `<div style="width:28px;height:28px;border-radius:9999px;background:#4f46e5;border:3px solid #ffffff;box-shadow:0 4px 12px rgba(79,70,229,0.45);"></div>`,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
  });
}

export default function MapPicker({
  lat,
  lng,
  onLocationSelect,
  readOnly = false,
  heightClass = 'h-64',
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const markerRef = useRef(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [searching, setSearching] = useState(false);
  const [locating, setLocating] = useState(false);
  const [geoError, setGeoError] = useState('');

  const hasCoords = typeof lat === 'number' && typeof lng === 'number';
  const initialLat = hasCoords ? lat : DEFAULT_CENTER[0];
  const initialLng = hasCoords ? lng : DEFAULT_CENTER[1];

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [initialLat, initialLng],
      zoom: hasCoords ? 15 : 12,
      scrollWheelZoom: !readOnly,
    });

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);

    if (hasCoords) {
      markerRef.current = L.marker([initialLat, initialLng], {
        icon: createPinIcon(),
      }).addTo(map);
    }

    if (!readOnly) {
      map.on('click', (e) => {
        const nextLat = Number(e.latlng.lat.toFixed(6));
        const nextLng = Number(e.latlng.lng.toFixed(6));
        if (markerRef.current) {
          markerRef.current.setLatLng([nextLat, nextLng]);
        } else {
          markerRef.current = L.marker([nextLat, nextLng], {
            icon: createPinIcon(),
          }).addTo(map);
        }
        onLocationSelect?.({ lat: nextLat, lng: nextLng });
      });
    }

    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      markerRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!mapRef.current || typeof lat !== 'number' || typeof lng !== 'number') return;
    if (markerRef.current) {
      markerRef.current.setLatLng([lat, lng]);
    } else {
      markerRef.current = L.marker([lat, lng], {
        icon: createPinIcon(),
      }).addTo(mapRef.current);
    }
    mapRef.current.setView([lat, lng], Math.max(mapRef.current.getZoom(), 14), {
      animate: true,
    });
  }, [lat, lng]);

  async function handleSearch(e) {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    setSearching(true);
    setGeoError('');
    try {
      const res = await fetch(
        `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(
          searchQuery.trim()
        )}`
      );
      const results = await res.json();
      if (!results.length) {
        setGeoError('Place not found. Try a broader landmark or click directly on the map.');
        return;
      }
      const first = results[0];
      const nextLat = Number(parseFloat(first.lat).toFixed(6));
      const nextLng = Number(parseFloat(first.lon).toFixed(6));
      onLocationSelect?.({
        lat: nextLat,
        lng: nextLng,
        address: first.display_name?.split(',').slice(0, 3).join(', '),
      });
    } catch {
      setGeoError('Address lookup failed. You can click directly on the map to drop a pin.');
    } finally {
      setSearching(false);
    }
  }

  function handleUseMyLocation() {
    if (!navigator.geolocation) {
      setGeoError('Geolocation is not supported by your browser.');
      return;
    }
    setLocating(true);
    setGeoError('');
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        onLocationSelect?.({
          lat: Number(pos.coords.latitude.toFixed(6)),
          lng: Number(pos.coords.longitude.toFixed(6)),
        });
        setLocating(false);
      },
      () => {
        setGeoError('Could not access GPS location. Please click on the map to pin.');
        setLocating(false);
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  }

  return (
    <div className="space-y-2.5">
      {!readOnly && (
        <div className="flex flex-wrap gap-2">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  handleSearch(e);
                }
              }}
              placeholder="Search landmark, street, or campus..."
              className="w-full rounded-xl border border-slate-300 bg-white py-2 pr-20 pl-9 text-sm text-slate-900 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20"
            />
            <button
              type="button"
              onClick={handleSearch}
              disabled={searching}
              className="absolute top-1.5 right-1.5 rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-200 disabled:opacity-50"
            >
              {searching ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : 'Find'}
            </button>
          </div>

          <button
            type="button"
            onClick={handleUseMyLocation}
            disabled={locating}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
          >
            {locating ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-600" />
            ) : (
              <LocateFixed className="h-3.5 w-3.5 text-indigo-600" />
            )}
            Use GPS
          </button>
        </div>
      )}

      {geoError && <p className="text-xs text-amber-700">{geoError}</p>}

      <div
        ref={containerRef}
        className={`w-full overflow-hidden rounded-xl border border-slate-200 ${heightClass}`}
      />

      {!readOnly && (
        <p className="text-xs text-slate-500">
          Click anywhere on the map to set the exact pin
          {hasCoords ? ` (${lat.toFixed(4)}, ${lng.toFixed(4)})` : ''}.
        </p>
      )}
    </div>
  );
}
