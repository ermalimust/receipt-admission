// Independent direct enumeration. No tree state merging or pruning by the DP.
// With both labels legal an unselected device can retain its label. Moving it
// cannot improve packing. Every pair of disjoint recipient subsets is visited.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <vector>
using U64 = std::uint64_t;
struct Helpers {
    U64 ordinary = 0, parity = 0;
    int n = 0;
};
using Mode = std::array<Helpers,3>;
int count(U64 x) {
    int k=0;
    while (x) { x&=x-1; ++k; }
    return k;
}
Mode construct(int N, unsigned set) {
    Mode a{};
    if(count(set)>1) a[0].ordinary = U64(set)<<N;
    for(int n=N;n>1;n/=2) {
        unsigned next=0;
        for(int i=0;i<n;i+=2) {
            unsigned mask=(set>>i)&3;
            if(!mask)continue;
            next|=1u<<(i/2);
            U64 p=U64(1) << ((n+i)/2);
            a[2].parity|=p;
            if(mask==3) a[1].parity|=p;
            else {
                U64 missing=U64(1)<<(n+i+(mask==1));
                a[0].ordinary|=missing;
                a[1].ordinary|=missing;
            }
        }
        set=next;
    }
    for(auto& h:a) h.n=count(h.ordinary)+count(h.parity);
    return a;
}
// a and b are the two demands and s is the typed intersection. Enumerate
// the shared context length and numbers from all three helper categories.
bool fit(int a,int b,int s,int notice) {
    for(int x=1;x<=135;x++) {
        int data=235-6-notice-x;
        int room=235-(x<135 ? 6+135-x:0);
        for(int c=0;c<=s;c++)
        for(int l=0;l<=a-s;l++)
        for(int r=0;r<=b-s;r++)
            if(34*(c+l+r)<=data && 34*(a-c-l)<=room && 34*(b-c-r)<=room) return true;
    }
    return false;
}
bool feasible[4][10][10][10];
bool match(const Helpers& a,const Helpers& b,int notice) {
    int overlap=count(a.ordinary&b.ordinary)+count(a.parity&b.parity);
    return a.n<=9 && b.n<=9 && feasible[notice][a.n][b.n][overlap];
}
bool can(const Mode& a,const Mode& b,int f,int notice) {
    if(f==2) return match(a[2],b[2],notice);
    for(int i=0;i<=f;i++)for(int j=0;j<=f;j++)if(match(a[i],b[j],notice))return true;
    return false;
}
int main() {
    const int notices[4]={0,62,63,64};
    for(int k=0;k<4;k++)for(int a=0;a<=9;a++)for(int b=0;b<=9;b++)
        for(int s=0;s<=std::min(a,b);s++) feasible[k][a][b][s]=fit(a,b,s,notices[k]);
    constexpr unsigned all=65535, zero=0x3333, one=0xcccc;
    const auto old0=construct(8,zero&255), old1=construct(8,one&255);
    bool valid[3][4]{};
    for(int f=0;f<3;f++)for(int k=0;k<4;k++)valid[f][k]=can(old0,old1,f,k);
    std::vector<Mode> h;
    for(unsigned i=0;i<=all;i++)h.push_back(construct(32,i));
    int best[3][17]{};
    unsigned total=0;
    for(unsigned a=0;a<=all;a++) {
        unsigned rest=all^a;
        for(unsigned b=rest;;b=(b-1)&rest) {
            ++total;
            int moves=count((a&one)|(b&zero)), q=count(a|b);
            for(int f=0;f<3;f++)if(q>best[f][moves] && valid[f][std::min(moves,3)] && can(h[a],h[b],f,0))
                best[f][moves]=q;
            if(!b)break;
        }
    }
    if(total!=43046721u) return 2;
    std::cout<<"max_changes,O,OM,AP\n";
    for(int i=0;i<=16;i++) {
        std::cout<<i;
        for(int f=0;f<3;f++) {
            if(i)best[f][i]=std::max(best[f][i],best[f][i-1]);
            std::cout<<','<<best[f][i];
        }
        std::cout<<'\n';
    }
    return best[0][8]!=10 || best[1][8]!=12 || best[2][8]!=14;
}
