package com.scaffold.system.controller;

import com.scaffold.common.domain.R;
import com.scaffold.common.exception.BusinessException;
import com.scaffold.system.domain.dto.SetupSuperAdminRequest;
import com.scaffold.system.domain.vo.SetupResultResponse;
import com.scaffold.system.domain.vo.SetupStatusResponse;
import com.scaffold.system.service.SetupService;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.net.InetAddress;

/** 首次启动的受限入口。接口公开是为了让未登录页面读取状态，写入仍只接受本机回环地址。 */
@RestController
@RequestMapping("/api/setup")
public class SetupController {

    private final SetupService service;

    public SetupController(SetupService service) {
        this.service = service;
    }

    @GetMapping("/status")
    public R<SetupStatusResponse> status(HttpServletRequest request) {
        boolean localAllowed = isLoopback(request);
        return R.success(service.status(localAllowed));
    }

    @PostMapping("/super-admin")
    public R<SetupResultResponse> createSuperAdmin(
            HttpServletRequest request,
            @RequestBody SetupSuperAdminRequest body
    ) {
        if (!isLoopback(request)) {
            throw new BusinessException(403, "初始化只能在服务器主机完成，请在安装程序所在电脑打开页面");
        }
        return R.success(service.createSuperAdmin(body));
    }

    /**
     * 只看 TCP 连接的真实远端地址，不采信 X-Forwarded-For 等客户端可伪造的请求头。
     * 本系统当前是局域网单机部署，127.0.0.1、::1 和 IPv4 映射的回环地址都允许。
     */
    private boolean isLoopback(HttpServletRequest request) {
        String remote = request.getRemoteAddr();
        try {
            return remote != null && InetAddress.getByName(remote).isLoopbackAddress();
        } catch (Exception ignored) {
            return false;
        }
    }
}
