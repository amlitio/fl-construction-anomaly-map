'use client';
import React, { useEffect, useRef } from 'react';
import mapboxgl from 'mapbox-gl';

export function MapView({ geojson, onClickFeature }: { geojson: any, onClickFeature: (p:any)=>void }) {
  const mapRef = useRef<mapboxgl.Map | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    mapboxgl.accessToken = process.env.NEXT_PUBLIC_MAPBOX_TOKEN || "";
    const map = new mapboxgl.Map({
      container: containerRef.current,
      style: "mapbox://styles/mapbox/streets-v12",
      center: [-80.1918, 25.7617],
      zoom: 10
    });
    map.addControl(new mapboxgl.NavigationControl(), 'top-right');
    mapRef.current = map;

    map.on('load', () => {
      map.addSource('permits', { type: 'geojson', data: geojson || {type:'FeatureCollection', features:[]} });
      map.addLayer({
        id: 'permits-circle',
        type: 'circle',
        source: 'permits',
        paint: {
          'circle-radius': 4,
          'circle-opacity': 0.8
        }
      });

      map.on('click', 'permits-circle', (e) => {
        const f = e.features?.[0] as any;
        if (f) onClickFeature(f.properties);
      });

      map.on('mouseenter', 'permits-circle', () => { map.getCanvas().style.cursor = 'pointer'; });
      map.on('mouseleave', 'permits-circle', () => { map.getCanvas().style.cursor = ''; });
    });

    return () => { map.remove(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const src = map.getSource('permits') as any;
    if (src) src.setData(geojson || {type:'FeatureCollection', features:[]});
  }, [geojson]);

  return <div ref={containerRef} style={{width:'100%', height:'70vh', borderRadius:8, overflow:'hidden'}} />;
}
