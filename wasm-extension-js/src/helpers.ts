import {
  GetNetworkStatusRequest,
  SystemTimeRequest,
} from "./protos/extensions_pb.js";
import { getNetworkStatus, systemTime } from "./generated_api.js";

/**
 * Returns the current host Unix timestamp in seconds.
 */
export async function unixTimestamp(): Promise<number> {
  const resp = await systemTime(new SystemTimeRequest());
  return Number(resp?.timestamp ?? 0n);
}

/**
 * Returns whether the host currently reports network connectivity.
 * Fails open (true) on host RPC error.
 */
export async function isOnline(): Promise<boolean> {
  try {
    const resp = await getNetworkStatus(new GetNetworkStatusRequest());
    return resp?.isOnline ?? true;
  } catch (err) {
    console.error("Failed to query network status:", err);
    return true;
  }
}
