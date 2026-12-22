/* The few functions a compiler expects from its runtime, written small. A real project has its own. */
#include <stddef.h>
#include <stdint.h>
void *memcpy(void*restrict d,const void*restrict s,size_t n){uint8_t*a=d;const uint8_t*b=s;while(n--)*a++=*b++;return d;}
void *memset(void*d,int c,size_t n){uint8_t*a=d;while(n--)*a++=(uint8_t)c;return d;}
int memcmp(const void*a,const void*b,size_t n){const uint8_t*p=a,*q=b;for(;n--;p++,q++)if(*p!=*q)return *p-*q;return 0;}
int bcmp(const void*a,const void*b,size_t n){return memcmp(a,b,n);}
void __aeabi_memcpy(void*d,const void*s,size_t n){memcpy(d,s,n);} void __aeabi_memcpy4(void*d,const void*s,size_t n){memcpy(d,s,n);}
void __aeabi_memclr(void*d,size_t n){memset(d,0,n);} void __aeabi_memclr4(void*d,size_t n){memset(d,0,n);} void __aeabi_memset(void*d,size_t n,int c){memset(d,c,n);}
void *memmove(void*d,const void*s,size_t n){uint8_t*a=d;const uint8_t*b=s;if(a<b)while(n--)*a++=*b++;else while(n--)a[n]=b[n];return d;}
void __aeabi_memmove(void*d,const void*s,size_t n){memmove(d,s,n);}
#if defined(__ARM_ARCH_6M__)
static uint64_t dm(uint32_t a,uint32_t b){uint32_t q=0,r=0;for(int i=31;i>=0;i--){r=r<<1|(a>>i&1);if(r>=b){r-=b;q|=1u<<i;}}return (uint64_t)r<<32|q;}
uint32_t __aeabi_uidiv(uint32_t a,uint32_t b){return (uint32_t)dm(a,b);} uint64_t __aeabi_uidivmod(uint32_t a,uint32_t b){return dm(a,b);}
uint64_t __aeabi_idivmod(int32_t a,int32_t b){uint64_t v=dm(a<0?-(uint32_t)a:a,b<0?-(uint32_t)b:b);uint32_t q=v,r=v>>32;if((a<0)!=(b<0))q=-q;if(a<0)r=-r;return (uint64_t)r<<32|q;}
int32_t __aeabi_idiv(int32_t a,int32_t b){return (int32_t)__aeabi_idivmod(a,b);}
uint64_t __aeabi_lmul(uint64_t a,uint64_t b){uint32_t x=a,y=b,p=(x&65535)*(y&65535),q=(x>>16)*(y&65535),r=(x&65535)*(y>>16),s=(x>>16)*(y>>16);uint64_t t=(uint64_t)p+((uint64_t)q<<16)+((uint64_t)r<<16)+((uint64_t)s<<32);return t+((uint64_t)(uint32_t)((uint32_t)(a>>32)*y+x*(uint32_t)(b>>32))<<32);}
#endif
/* 64-bit division, one bit at a time. */
static uint64_t divide(uint64_t a,uint64_t b,uint64_t*rest){uint64_t q=0,r=0;for(int i=63;i>=0;i--){r=r<<1|((uint32_t)(a>>32)>>31);a<<=1;q<<=1;if(r>=b){r-=b;q|=1;}}*rest=r;return q;}
int64_t __divmoddi4(int64_t a,int64_t b,int64_t*rest){uint64_t r,q=divide(a<0?-(uint64_t)a:(uint64_t)a,b<0?-(uint64_t)b:(uint64_t)b,&r);*rest=a<0?-r:r;return (a<0)!=(b<0)?-q:q;}
#if defined(__arm__)
void __aeabi_memcpy8(void*d,const void*s,size_t n){memcpy(d,s,n);} void __aeabi_memclr8(void*d,size_t n){memset(d,0,n);}
__attribute__((naked)) void __aeabi_ldivmod(void){__asm__("push {r6,lr}\nsub sp,#16\nadd r6,sp,#8\nstr r6,[sp]\nbl __divmoddi4\nldr r2,[sp,#8]\nldr r3,[sp,#12]\nadd sp,#16\npop {r6,pc}");}
#else
int64_t __divdi3(int64_t a,int64_t b){int64_t r;return __divmoddi4(a,b,&r);} int64_t __moddi3(int64_t a,int64_t b){int64_t r;__divmoddi4(a,b,&r);return r;}
#endif
#if defined(__ARM_ARCH_6M__)
typedef union{uint64_t v;struct{uint32_t l,h;};}Two;
uint64_t __aeabi_llsl(uint64_t a,int n){Two t={a};if(n>31){t.h=t.l<<(n-32);t.l=0;}else if(n){t.h=t.h<<n|t.l>>(32-n);t.l<<=n;}return t.v;}
uint64_t __aeabi_llsr(uint64_t a,int n){Two t={a};if(n>31){t.l=t.h>>(n-32);t.h=0;}else if(n){t.l=t.l>>n|t.h<<(32-n);t.h>>=n;}return t.v;}
int64_t __aeabi_lasr(int64_t a,int n){Two t={(uint64_t)a};if(n>31){t.l=(uint32_t)((int32_t)t.h>>(n-32));t.h=(uint32_t)((int32_t)t.h>>31);}else if(n){t.l=t.l>>n|t.h<<(32-n);t.h=(uint32_t)((int32_t)t.h>>n);}return (int64_t)t.v;}
#endif
