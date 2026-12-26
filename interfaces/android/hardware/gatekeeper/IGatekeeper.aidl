// Verification-only client for the stable Android hardware Gatekeeper v1 contract.
// v1 defines verify as the fourth method. No management methods are exposed.
package android.hardware.gatekeeper;
import android.hardware.gatekeeper.GatekeeperVerifyResponse;
@VintfStability
@SensitiveData
interface IGatekeeper {
    const int STATUS_OK = 0;
    const int STATUS_REENROLL = 1;
    const int ERROR_RETRY_TIMEOUT = -2;
    GatekeeperVerifyResponse verify(in int user, in long challenge,
                       in byte[] enrollment, in byte[] supplied) = 3;
}
