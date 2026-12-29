export interface DeviceSummary {
  id: string;
  deviceUid: string;
  connectionStatus: string;
  lastSeenAt: string | null;
  isSimulation: boolean;
  hardwareBoard?: string | null;
  source?: string;
}

export interface PressureReading {
  sensorId: string;
  zone: string;
  value: number | null;
  raw?: number;
  timestamp?: string;
  temperatureCelsius?: number | null;
  source: 'hardware' | 'simulation' | 'unknown';
  status?: string;
  sequenceNumber?: number | null;
}

export interface AlertItem {
  id: string;
  device_id: string;
  patient_id?: string | null;
  type: string;
  severity: string;
  status: string;
  title: string;
  message: string;
  created_at: string;
  context?: Record<string, unknown>;
}

export interface RiskLatest {
  deviceId: string;
  riskLevel: 'LOW' | 'MEDIUM' | 'HIGH' | 'EMERGENCY' | 'UNKNOWN';
  overallRiskScore: number;
  pressureScore?: number;
  pressureDurationScore?: number;
  temperatureScore?: number;
  movementScore?: number;
  pressureTrendScore?: number;
  pressureDistributionScore?: number;
  timestamp?: string;
}

export interface RiskHistoryPoint {
  timestamp?: string;
  riskLevel: 'LOW' | 'MEDIUM' | 'HIGH' | 'EMERGENCY' | 'UNKNOWN';
  overallRiskScore: number;
  pressureScore?: number;
  temperatureScore?: number;
}

export interface LatestTelemetry {
  deviceId: string;
  timestamp?: string | null;
  temperatureCelsius?: number | null;
  humidityPercent?: number | null;
  readings: PressureReading[];
  receivedAt?: string | null;
  serverTime?: string;
  receiptAgeSeconds?: number | null;
  freshnessKnown?: boolean;
  sequenceNumber?: number | null;
  source?: string | null;
  deviceSource?: string | null;
  hardwareBoard?: string | null;
  sessionId?: string | null;
  sessionNote?: string;
  systemFaults?: string[];
  risk?: RiskLatest | null;
  onDeviceAi?: {
    modelVersion: string;
    featureVersion: string;
    riskClass: 'LOW' | 'MEDIUM' | 'HIGH' | 'EMERGENCY';
    confidence: number;
    probabilities: Record<'LOW' | 'MEDIUM' | 'HIGH' | 'EMERGENCY', number>;
  } | null;
  pressureCalibration?: {
    unit: 'normalized' | string;
    calibrated: boolean;
    calibrationStatus: string;
    experimentalDataAvailable: boolean;
    referenceDataset?: string;
    sensorScope?: string;
  };
}

export interface MLPrediction {
  deviceId?: string;
  status: 'available' | 'unavailable' | 'error';
  riskLevel?: 'LOW' | 'MEDIUM' | 'HIGH' | 'EMERGENCY' | null;
  confidence?: number | null;
  probability?: number | null;
  modelName?: string | null;
  modelVersion?: string | null;
  featureVersion?: string | null;
  timestamp?: string | null;
  message?: string | null;
  probabilities?: Record<string, number> | null;
}

export interface MLStatus {
  status: 'available' | 'unavailable' | 'incompatible' | 'unapproved' | 'error';
  message?: string;
  currentFeatureVersion?: string;
  artifactFeatureVersion?: string;
  currentLabelPolicyVersion?: string;
  artifactLabelPolicyVersion?: string;
  retrainingRequired?: boolean;
  modelPath: string;
  datasetPath: string;
  evaluation?: Record<string, unknown> | null;
  safetyNote: string;
  artifactStatus?: string;
  evaluationNotice?: string;
}
