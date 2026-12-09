package com.bankpilot.demo;

import jakarta.servlet.http.HttpServletRequest;
import java.net.InetAddress;
import java.net.UnknownHostException;

/**
 * LOCAL DEMO ONLY: decides whether a request may read a demonstration OTP.
 *
 * <p>The original guard only accepted loopback, which breaks the Docker demo because the
 * Python agent calls Java from another container (a private-network address). Loopback,
 * site-local (RFC 1918) and link-local peers are accepted so the one-click demo works;
 * everything else is refused. The endpoints using this helper are already gated by
 * {@code bankpilot.demo.otp.debug-enabled} and must never be enabled outside an isolated
 * demo environment.</p>
 */
final class DemoPeer {
    private DemoPeer() { }

    static boolean allowed(HttpServletRequest request) {
        if (request == null) return false;
        String remote = request.getRemoteAddr();
        if (remote == null || remote.isBlank()) return false;
        if ("127.0.0.1".equals(remote) || "::1".equals(remote) || "0:0:0:0:0:0:0:1".equals(remote)) {
            return true;
        }
        try {
            InetAddress address = InetAddress.getByName(remote);
            return address.isSiteLocalAddress() || address.isLinkLocalAddress()
                || address.isLoopbackAddress();
        } catch (UnknownHostException unsupported) {
            return false;
        }
    }
}
