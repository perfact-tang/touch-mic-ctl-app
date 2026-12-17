#import <Cocoa/Cocoa.h>

NSString *LoopbackUID(void);

@interface InputSwitch : NSObject
- (void)refreshLanguage;
- (void)start;
- (void)sound;
- (void)stop;
@end
