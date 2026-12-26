// V1 verification result. Use the platform's existing KeyMint type.
package android.hardware.gatekeeper;
import android.hardware.security.keymint.HardwareAuthToken;
@VintfStability
parcelable GatekeeperVerifyResponse {
    int statusCode;
    int timeoutMs;
    HardwareAuthToken hardwareAuthToken;
}
