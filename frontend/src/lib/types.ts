export type SearchResult = {
  type: "license"|"entity"|"permit"|"address";
  id: string;
  label: string;
  subtitle?: string;
  score?: number;
};

export type GeoJSON = {
  type: "FeatureCollection";
  features: Array<{
    type: "Feature";
    geometry: any;
    properties: any;
  }>;
};
