#import "WifiServer.h"
#import <ApplicationServices/ApplicationServices.h>
#import <arpa/inet.h>
#import <errno.h>
#import <netinet/in.h>
#import <netinet/tcp.h>
#import <Security/Security.h>
#import <sys/socket.h>
#import <unistd.h>

static const uint16_t kDiscoveryPort = 47821;
static const uint16_t kControlPort = 47822;
static const int kMaxTokens = 32;

static NSString *randomHex(size_t bytes) {
    uint8_t buf[32];
    if (bytes > sizeof(buf)) bytes = sizeof(buf);
    if (SecRandomCopyBytes(kSecRandomDefault, bytes, buf) != errSecSuccess) {
        arc4random_buf(buf, bytes);
    }
    NSMutableString *out = [NSMutableString stringWithCapacity:bytes * 2];
    for (size_t i = 0; i < bytes; i++) [out appendFormat:@"%02x", buf[i]];
    return out;
}

static BOOL readExact(int fd, void *buf, size_t len) {
    uint8_t *p = (uint8_t *)buf;
    size_t got = 0;
    while (got < len) {
        ssize_t n = recv(fd, p + got, len - got, 0);
        if (n <= 0) return NO;
        got += (size_t)n;
    }
    return YES;
}

static BOOL writeAll(int fd, const void *buf, size_t len) {
    const uint8_t *p = (const uint8_t *)buf;
    size_t sent = 0;
    while (sent < len) {
        ssize_t n = send(fd, p + sent, len - sent, 0);
        if (n <= 0) return NO;
        sent += (size_t)n;
    }
    return YES;
}

// Map USB HID keyboard usage ID (4..101) to macOS CGKeyCode, or -1 if unmapped.
static int hidToMacKeyCode(uint8_t usage) {
    static const int table[102] = {
        [4]=0, [5]=11, [6]=8, [7]=2, [8]=14, [9]=3, [10]=5, [11]=4, [12]=34, [13]=38,
        [14]=40, [15]=37, [16]=46, [17]=45, [18]=31, [19]=35, [20]=12, [21]=15, [22]=1,
        [23]=17, [24]=32, [25]=9, [26]=13, [27]=7, [28]=16, [29]=6,
        [30]=18, [31]=19, [32]=20, [33]=21, [34]=23, [35]=22, [36]=26, [37]=28, [38]=25, [39]=29,
        [40]=36, [41]=53, [42]=51, [43]=48, [44]=49, [45]=27, [46]=24, [47]=33, [48]=30,
        [49]=42, [50]=42, [51]=41, [52]=39, [53]=50, [54]=43, [55]=47, [56]=44, [57]=57,
        [58]=122, [59]=120, [60]=99, [61]=118, [62]=96, [63]=97, [64]=98, [65]=100,
        [66]=101, [67]=109, [68]=103, [69]=111,
        [73]=114, [74]=115, [75]=116, [76]=117, [77]=119, [78]=121,
        [79]=124, [80]=123, [81]=125, [82]=126,
        [83]=71, [84]=75, [85]=67, [86]=78, [87]=69, [88]=76,
        [89]=83, [90]=84, [91]=85, [92]=86, [93]=87, [94]=88, [95]=89, [96]=91, [97]=92,
        [98]=82, [99]=65
    };
    if (usage < 4 || usage >= 102) return -1;
    if (usage == 4) return 0; // 'A' has CGKeyCode 0
    return table[usage] ? table[usage] : -1;
}

static CGEventFlags modsToMacFlags(uint16_t mods) {
    CGEventFlags flags = 0;
    if (mods & (1 | 16)) flags |= kCGEventFlagMaskControl;
    if (mods & (2 | 32)) flags |= kCGEventFlagMaskShift;
    if (mods & (4 | 64)) flags |= kCGEventFlagMaskAlternate;
    if (mods & (8 | 128)) flags |= kCGEventFlagMaskCommand;
    return flags;
}

@interface WifiServer () {
    int _udpFd;
    int _tcpFd;
    int _activeControlFd;
    uint8_t _buttons;
    dispatch_queue_t _queue;
    NSMutableArray<NSString *> *_tokens;
}
@property (nonatomic, readwrite) BOOL running;
@property (nonatomic, readwrite, copy) NSString *pin;
@property (nonatomic, readwrite, copy) NSString *deviceId;
@end

@implementation WifiServer

- (instancetype)init {
    self = [super init];
    if (self) {
        _udpFd = -1;
        _tcpFd = -1;
        _activeControlFd = -1;
        _queue = dispatch_queue_create("com.vibecodingjapan.touchmic.wifi", DISPATCH_QUEUE_CONCURRENT);
        NSUserDefaults *defaults = NSUserDefaults.standardUserDefaults;
        NSString *savedId = [defaults stringForKey:@"TouchMicWifiId"];
        if (!savedId || ![savedId hasPrefix:@"wifi:"] || savedId.length < 17) {
            savedId = [@"wifi:" stringByAppendingString:randomHex(6)];
            [defaults setObject:savedId forKey:@"TouchMicWifiId"];
        }
        self.deviceId = savedId;
        NSArray *savedTokens = [defaults arrayForKey:@"TouchMicWifiTokens"];
        _tokens = savedTokens ? [savedTokens mutableCopy] : [NSMutableArray array];
        self.pin = [NSString stringWithFormat:@"%06u", arc4random_uniform(1000000)];
    }
    return self;
}

- (BOOL)hasToken:(NSString *)token {
    @synchronized (_tokens) {
        return token.length >= 16 && [_tokens containsObject:token];
    }
}

- (NSString *)issueToken {
    NSString *token = randomHex(16);
    @synchronized (_tokens) {
        [_tokens addObject:token];
        while ((int)_tokens.count > kMaxTokens) [_tokens removeObjectAtIndex:0];
        [NSUserDefaults.standardUserDefaults setObject:[_tokens copy] forKey:@"TouchMicWifiTokens"];
    }
    return token;
}

- (BOOL)start {
    if (self.running) return YES;
    self.pin = [NSString stringWithFormat:@"%06u", arc4random_uniform(1000000)];

    int tcp = -1;
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_ANY);
    addr.sin_port = htons(kControlPort);
    int one = 1;
    for (int attempt = 0; attempt < 5; attempt++) {
        tcp = socket(AF_INET, SOCK_STREAM, 0);
        if (tcp < 0) return NO;
        setsockopt(tcp, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
        if (bind(tcp, (struct sockaddr *)&addr, sizeof(addr)) == 0 && listen(tcp, 8) == 0) {
            break;
        }
        int err = errno;
        close(tcp);
        tcp = -1;
        if (err != EADDRINUSE || attempt == 4) {
            NSLog(@"TouchMic Wi-Fi TCP bind(%u) failed: %s", kControlPort, strerror(err));
            return NO;
        }
        usleep(200000);
    }

    int udp = socket(AF_INET, SOCK_DGRAM, 0);
    if (udp < 0) {
        close(tcp);
        return NO;
    }
    setsockopt(udp, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
    setsockopt(udp, SOL_SOCKET, SO_REUSEPORT, &one, sizeof(one));
    setsockopt(udp, SOL_SOCKET, SO_BROADCAST, &one, sizeof(one));
    addr.sin_port = htons(kDiscoveryPort);
    if (bind(udp, (struct sockaddr *)&addr, sizeof(addr)) != 0) {
        NSLog(@"TouchMic Wi-Fi UDP bind(%u) failed: %s", kDiscoveryPort, strerror(errno));
        close(udp);
        close(tcp);
        return NO;
    }

    _tcpFd = tcp;
    _udpFd = udp;
    self.running = YES;

    dispatch_async(_queue, ^{ [self udpLoop:udp]; });
    dispatch_async(_queue, ^{ [self tcpLoop:tcp]; });
    return YES;
}

- (void)stop {
    if (!self.running) return;
    self.running = NO;
    int u = _udpFd; _udpFd = -1;
    int t = _tcpFd; _tcpFd = -1;
    int c = _activeControlFd; _activeControlFd = -1;
    if (u >= 0) { shutdown(u, SHUT_RDWR); close(u); }
    if (t >= 0) { shutdown(t, SHUT_RDWR); close(t); }
    if (c >= 0) { shutdown(c, SHUT_RDWR); close(c); }
    [self releaseInput];
}

- (NSData *)announcementData {
    NSString *host = NSProcessInfo.processInfo.hostName ?: @"Mac";
    NSDictionary *payload = @{
        @"magic": @"TMC1HOST",
        @"id": self.deviceId,
        @"name": host,
        @"os": @"macOS",
        @"port": @(kControlPort),
        @"version": @"1.4.0"
    };
    return [NSJSONSerialization dataWithJSONObject:payload options:0 error:nil];
}

- (void)udpLoop:(int)udp {
    uint8_t buf[256];
    while (self.running) {
        struct sockaddr_in peer;
        socklen_t peerLen = sizeof(peer);
        ssize_t n = recvfrom(udp, buf, sizeof(buf), 0, (struct sockaddr *)&peer, &peerLen);
        if (n <= 0) break;
        if (n >= 8 && memcmp(buf, "TMC1SCAN", 8) == 0) {
            NSData *reply = [self announcementData];
            if (reply) sendto(udp, reply.bytes, reply.length, 0, (struct sockaddr *)&peer, peerLen);
        }
    }
}

- (void)tcpLoop:(int)tcp {
    while (self.running) {
        struct sockaddr_in peer;
        socklen_t peerLen = sizeof(peer);
        int client = accept(tcp, (struct sockaddr *)&peer, &peerLen);
        if (client < 0) break;
        int one = 1;
        setsockopt(client, IPPROTO_TCP, TCP_NODELAY, &one, sizeof(one));
        dispatch_async(_queue, ^{ [self handleClient:client]; });
    }
}

- (void)notifyStatus:(NSString *)text {
    id<WifiServerDelegate> d = self.delegate;
    if (d) {
        dispatch_async(dispatch_get_main_queue(), ^{ [d wifiStatusChanged:text]; });
    }
}

- (void)handleClient:(int)fd {
    struct timeval tv = { .tv_sec = 5, .tv_usec = 0 };
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
    uint8_t magic[8];
    if (!readExact(fd, magic, 8)) { close(fd); return; }

    if (memcmp(magic, "TMC1WIF1", 8) == 0) {
        uint8_t authLen = 0, nameLen = 0;
        if (!readExact(fd, &authLen, 1)) { close(fd); return; }
        NSMutableData *authBuf = [NSMutableData dataWithLength:authLen];
        if (authLen && !readExact(fd, authBuf.mutableBytes, authLen)) { close(fd); return; }
        if (!readExact(fd, &nameLen, 1)) { close(fd); return; }
        NSMutableData *nameBuf = [NSMutableData dataWithLength:nameLen];
        if (nameLen && !readExact(fd, nameBuf.mutableBytes, nameLen)) { close(fd); return; }

        NSString *auth = [[NSString alloc] initWithData:authBuf encoding:NSUTF8StringEncoding] ?: @"";
        NSString *peer = [[NSString alloc] initWithData:nameBuf encoding:NSUTF8StringEncoding] ?: @"Phone";
        NSString *token = nil;
        if ([auth hasPrefix:@"PIN:"]) {
            if ([[auth substringFromIndex:4] isEqualToString:self.pin]) token = [self issueToken];
        } else if ([auth hasPrefix:@"TOK:"]) {
            NSString *candidate = [auth substringFromIndex:4];
            if ([self hasToken:candidate]) token = candidate;
        }
        if (!token) {
            writeAll(fd, "TMC1DENY", 8);
            close(fd);
            return;
        }
        NSData *tokData = [token dataUsingEncoding:NSASCIIStringEncoding];
        uint8_t reply[9 + 64];
        memcpy(reply, "TMC1AUTH", 8);
        reply[8] = (uint8_t)tokData.length;
        memcpy(reply + 9, tokData.bytes, tokData.length);
        if (!writeAll(fd, reply, 9 + tokData.length)) { close(fd); return; }
        [self serveControl:fd peerName:peer];
    } else if (memcmp(magic, "TMC1WTXT", 8) == 0 || memcmp(magic, "TMC1WFUN", 8) == 0 ||
               memcmp(magic, "TMC1WSCR", 8) == 0 || memcmp(magic, "TMC1WPIC", 8) == 0) {
        uint8_t tokLen = 0;
        if (!readExact(fd, &tokLen, 1)) { close(fd); return; }
        NSMutableData *tokBuf = [NSMutableData dataWithLength:tokLen];
        if (tokLen && !readExact(fd, tokBuf.mutableBytes, tokLen)) { close(fd); return; }
        NSString *tok = [[NSString alloc] initWithData:tokBuf encoding:NSASCIIStringEncoding] ?: @"";
        if (![self hasToken:tok]) { writeAll(fd, "TMC1DENY", 8); close(fd); return; }
        if (memcmp(magic, "TMC1WSCR", 8) == 0 || memcmp(magic, "TMC1WPIC", 8) == 0) {
            struct timeval longTv = { .tv_sec = 20, .tv_usec = 0 };
            setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &longTv, sizeof(longTv));
        }
        uint8_t cmd[8];
        if (!readExact(fd, cmd, 8)) { close(fd); return; }
        if (memcmp(cmd, "TMC1TXT!", 8) == 0) {
            if (!writeAll(fd, "TMC1INP!", 8)) { close(fd); return; }
            uint32_t netSize = 0;
            if (!readExact(fd, &netSize, 4)) { close(fd); return; }
            uint32_t size = ntohl(netSize);
            if (size == 0 || size > 16384) { close(fd); return; }
            NSMutableData *textData = [NSMutableData dataWithLength:size];
            if (!readExact(fd, textData.mutableBytes, size)) { close(fd); return; }
            if (memchr(textData.bytes, 0, size)) { close(fd); return; }
            NSString *text = [[NSString alloc] initWithData:textData encoding:NSUTF8StringEncoding];
            __block BOOL ok = NO;
            if (text.length) {
                dispatch_sync(dispatch_get_main_queue(), ^{ ok = [self.delegate wifiStageText:text]; });
            }
            if (ok) writeAll(fd, "TMC1PST!", 8);
        } else if (memcmp(cmd, "TMC1FUN!", 8) == 0) {
            if (!writeAll(fd, "TMC1INP!", 8)) { close(fd); return; }
            uint8_t count = 0;
            if (!readExact(fd, &count, 1) || count < 1 || count > 20) { close(fd); return; }
            __block BOOL ok = NO;
            dispatch_sync(dispatch_get_main_queue(), ^{ ok = [self.delegate wifiSendFn:count]; });
            writeAll(fd, ok ? "TMC1OK!!" : "TMC1AX!!", 8);
        } else if (memcmp(cmd, "TMC1SCR!", 8) == 0) {
            __block NSData *shot = nil;
            dispatch_sync(dispatch_get_main_queue(), ^{ shot = [self.delegate wifiCaptureScreenshot]; });
            if (shot.length > 0 && shot.length <= 16777216) {
                uint32_t netSize = htonl((uint32_t)shot.length);
                if (writeAll(fd, "TMC1IMG!", 8) && writeAll(fd, &netSize, 4)) {
                    writeAll(fd, shot.bytes, shot.length);
                }
            } else {
                writeAll(fd, "TMC1ERR!", 8);
            }
        } else if (memcmp(cmd, "TMC1PIC!", 8) == 0) {
            if (!writeAll(fd, "TMC1INP!", 8)) { close(fd); return; }
            uint8_t extLen = 0;
            if (!readExact(fd, &extLen, 1) || extLen < 1 || extLen > 8) { close(fd); return; }
            char extBuf[9] = {0};
            if (!readExact(fd, extBuf, extLen)) { close(fd); return; }
            uint32_t netSize = 0;
            if (!readExact(fd, &netSize, 4)) { close(fd); return; }
            uint32_t size = ntohl(netSize);
            if (size == 0 || size > 16777216) { close(fd); return; }
            NSMutableData *imgData = [NSMutableData dataWithLength:size];
            if (!readExact(fd, imgData.mutableBytes, size)) { close(fd); return; }
            NSString *ext = [NSString stringWithUTF8String:extBuf] ?: @"jpg";
            __block NSInteger res = 0;
            dispatch_sync(dispatch_get_main_queue(), ^{ res = [self.delegate wifiStageImage:imgData ext:ext]; });
            if (res == 1) writeAll(fd, "TMC1PST!", 8);
            else if (res == 2) writeAll(fd, "TMC1SAV!", 8);
            else writeAll(fd, "TMC1ERR!", 8);
        }
        close(fd);
    } else {
        close(fd);
    }
}

- (void)serveControl:(int)fd peerName:(NSString *)peer {
    int prev = _activeControlFd;
    _activeControlFd = fd;
    if (prev >= 0 && prev != fd) { shutdown(prev, SHUT_RDWR); close(prev); }

    struct timeval tv = { .tv_sec = 15, .tv_usec = 0 };
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
    [self notifyStatus:peer];

    if (!CGPreflightPostEventAccess()) {
        dispatch_async(dispatch_get_main_queue(), ^{ CGRequestPostEventAccess(); });
    }

    while (self.running) {
        uint8_t pktType = 0;
        if (!readExact(fd, &pktType, 1)) break;
        if (pktType == 1) {
            uint8_t body[9];
            if (!readExact(fd, body, 9)) break;
            uint8_t btn = body[0];
            int16_t dx = (int16_t)((body[1] << 8) | body[2]);
            int16_t dy = (int16_t)((body[3] << 8) | body[4]);
            int16_t wheel = (int16_t)((body[5] << 8) | body[6]);
            int16_t pan = (int16_t)((body[7] << 8) | body[8]);
            [self injectMouse:btn dx:dx dy:dy wheel:wheel pan:pan];
        } else if (pktType == 2) {
            uint8_t body[4];
            if (!readExact(fd, body, 4)) break;
            uint16_t mods = (uint16_t)((body[0] << 8) | body[1]);
            uint8_t usage = body[2];
            uint8_t repeat = body[3];
            [self injectKey:mods usage:usage repeat:repeat];
        } else if (pktType == 3) {
            [self releaseInput];
        } else if (pktType == 4) {
            uint8_t pong = 4;
            if (!writeAll(fd, &pong, 1)) break;
        } else {
            break;
        }
    }

    if (_activeControlFd == fd) _activeControlFd = -1;
    [self releaseInput];
    close(fd);
    [self notifyStatus:nil];
}

- (void)injectMouse:(uint8_t)button dx:(int16_t)dx dy:(int16_t)dy wheel:(int16_t)wheel pan:(int16_t)pan {
    CGEventRef current = CGEventCreate(NULL);
    CGPoint pos = current ? CGEventGetLocation(current) : CGPointZero;
    if (current) CFRelease(current);
    pos.x += dx;
    pos.y += dy;

    uint8_t prev = _buttons;
    button &= 0x07;
    if (dx || dy) {
        CGEventType moveType = (button & 1) ? kCGEventLeftMouseDragged
            : ((button & 2) ? kCGEventRightMouseDragged : kCGEventMouseMoved);
        CGMouseButton mb = (button & 2) ? kCGMouseButtonRight : kCGMouseButtonLeft;
        CGEventRef ev = CGEventCreateMouseEvent(NULL, moveType, pos, mb);
        if (ev) {
            CGEventSetIntegerValueField(ev, kCGMouseEventDeltaX, dx);
            CGEventSetIntegerValueField(ev, kCGMouseEventDeltaY, dy);
            CGEventPost(kCGHIDEventTap, ev);
            CFRelease(ev);
        }
    }
    if (button != prev) {
        const struct { uint8_t mask; CGEventType down; CGEventType up; CGMouseButton btn; } map[3] = {
            {1, kCGEventLeftMouseDown, kCGEventLeftMouseUp, kCGMouseButtonLeft},
            {2, kCGEventRightMouseDown, kCGEventRightMouseUp, kCGMouseButtonRight},
            {4, kCGEventOtherMouseDown, kCGEventOtherMouseUp, kCGMouseButtonCenter}
        };
        for (int i = 0; i < 3; i++) {
            BOOL was = (prev & map[i].mask) != 0;
            BOOL now = (button & map[i].mask) != 0;
            if (now != was) {
                CGEventRef ev = CGEventCreateMouseEvent(NULL, now ? map[i].down : map[i].up, pos, map[i].btn);
                if (ev) { CGEventPost(kCGHIDEventTap, ev); CFRelease(ev); }
            }
        }
        _buttons = button;
    }
    if (wheel || pan) {
        CGEventRef ev = CGEventCreateScrollWheelEvent(NULL, kCGScrollEventUnitLine, 2, wheel, pan);
        if (ev) { CGEventPost(kCGHIDEventTap, ev); CFRelease(ev); }
    }
}

static CGEventFlags extraFlagsForMacKeyCode(int code) {
    if (code >= 123 && code <= 126) {
        return kCGEventFlagMaskNumericPad | kCGEventFlagMaskSecondaryFn;
    }
    switch (code) {
        case 122: case 120: case 99: case 118: case 96: case 97:
        case 98: case 100: case 101: case 109: case 103: case 111:
        case 114: case 115: case 116: case 117: case 119: case 121:
            return kCGEventFlagMaskSecondaryFn;
        default:
            return 0;
    }
}

- (void)injectKey:(uint16_t)mods usage:(uint8_t)usage repeat:(uint8_t)repeat {
    int code = usage ? hidToMacKeyCode(usage) : -1;
    CGEventFlags flags = modsToMacFlags(mods);
    if (code < 0 && !flags) return;

    static const struct { uint16_t bit; CGKeyCode key; CGEventFlags flag; } modMap[8] = {
        {1,   59, kCGEventFlagMaskControl},
        {2,   56, kCGEventFlagMaskShift},
        {4,   58, kCGEventFlagMaskAlternate},
        {8,   55, kCGEventFlagMaskCommand},
        {16,  62, kCGEventFlagMaskControl},
        {32,  60, kCGEventFlagMaskShift},
        {64,  61, kCGEventFlagMaskAlternate},
        {128, 54, kCGEventFlagMaskCommand},
    };
    CGKeyCode activeKeys[8];
    CGEventFlags activeFlags[8];
    int activeCount = 0;
    for (int i = 0; i < 8; i++) {
        if (mods & modMap[i].bit) {
            activeKeys[activeCount] = modMap[i].key;
            activeFlags[activeCount] = modMap[i].flag;
            activeCount++;
        }
    }

    CGEventSourceRef src = CGEventSourceCreate(kCGEventSourceStateHIDSystemState);
    CGEventFlags keyFlags = flags | (code >= 0 ? extraFlagsForMacKeyCode(code) : 0);
    int count = repeat < 1 ? 1 : (repeat > 20 ? 20 : repeat);
    for (int i = 0; i < count; i++) {
        CGEventFlags held = 0;
        for (int m = 0; m < activeCount; m++) {
            held |= activeFlags[m];
            CGEventRef modDown = CGEventCreateKeyboardEvent(src, activeKeys[m], true);
            if (modDown) {
                CGEventSetFlags(modDown, held);
                CGEventPost(kCGHIDEventTap, modDown);
                CFRelease(modDown);
            }
        }
        if (activeCount > 0) usleep(8000);
        if (code >= 0) {
            CGEventRef down = CGEventCreateKeyboardEvent(src, (CGKeyCode)code, true);
            CGEventRef up = CGEventCreateKeyboardEvent(src, (CGKeyCode)code, false);
            if (down) { CGEventSetFlags(down, keyFlags); CGEventPost(kCGHIDEventTap, down); CFRelease(down); }
            usleep(8000);
            if (up) { CGEventSetFlags(up, keyFlags); CGEventPost(kCGHIDEventTap, up); CFRelease(up); }
        }
        if (activeCount > 0) usleep(8000);
        for (int m = activeCount - 1; m >= 0; m--) {
            held &= ~activeFlags[m];
            CGEventRef modUp = CGEventCreateKeyboardEvent(src, activeKeys[m], false);
            if (modUp) {
                CGEventSetFlags(modUp, held);
                CGEventPost(kCGHIDEventTap, modUp);
                CFRelease(modUp);
            }
        }
        if (i + 1 < count) usleep(30000);
    }
    if (src) CFRelease(src);
}

- (void)releaseInput {
    if (_buttons) [self injectMouse:0 dx:0 dy:0 wheel:0 pan:0];
}

@end
