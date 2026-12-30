// Independent enumeration for the typed O and OM variants of the star trial.
// Read an order number and twelve distinct leaf indices. Visit all 4^12
// assignments, including deferral. Keep one maximizer per sufficient state.
// Each OM group chooses one rule per wave. Hash and parity node IDs are disjoint.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <map>
#include <string>
#include <unordered_map>
#include <vector>
using U=std::uint64_t;
constexpr unsigned all=4095u;
using Labels=std::array<unsigned,3>;
static unsigned small[65536];
int bits(U a){return small[a&65535]+small[(a>>16)&65535]+small[(a>>32)&65535]+small[a>>48];}
struct Helpers {
    U h=0,p=0;
    unsigned n=0;
};
using Pair=std::array<Helpers,2>;
Pair items(unsigned active) {
    Pair z{};
    if(bits(active)>1)z[0].h=U(active)<<32;
    for(int n=32;n>1;n/=2){
        unsigned mask=0;
        for(int i=0;i<n;i+=2){
            unsigned m=(active>>i)&3;
            if(m==0)continue;
            mask|=1u<<(i>>1);
            if(m==3) z[1].p|=U(1)<<((n+i)>>1);
            else {
                auto v=U(1)<<(n+i+(m==1));
                z[0].h|=v;
                z[1].h|=v;
            }
        }
        active=mask;
    }
    for(auto& x:z)x.n=bits(x.h)+bits(x.p);
    return z;
}
int overlap(const Helpers& a,const Helpers& b) {
    return bits(a.h&b.h)+bits(a.p&b.p);
}
U sig(const Helpers& a,const Helpers& b,const Helpers& c) {
    int t=bits(a.h&b.h&c.h)+bits(a.p&b.p&c.p);
    int ab=overlap(a,b)-t,ac=overlap(a,c)-t,bc=overlap(b,c)-t;
    U s[]={a.n-ab-ac-t,b.n-ab-bc-t,U(ab),c.n-ac-bc-t,U(ac),U(bc),U(t)};
    U key=0;
    for(int i=0;i<7;i++)key|=s[i]<<(i*4);
    return key;
}
struct Best {
    // score (4 bits), rule bits (3), owner assignment (24)
    unsigned table[3][9]={};
};
int main(){
    for(unsigned i=1;i<=65535;i++)small[i]=small[i/2]+(i&1u);
    const char* before[]={"001122001122","012012012012","000112000112"};
    Labels label[3]{};
    for(int j=0;j<3;j++)for(int i=0;i<12;i++)label[j][before[j][i]-'0']|=1u<<i;
    int order;
    while(std::cin>>order){
        unsigned leaves[4096]={};
        for(unsigned i=0;i<12;i++){
            unsigned pos;
            if(!(std::cin>>pos)||pos>=32||(leaves[(1u<<i)-1]&(1u<<pos)))return 2;
            for(unsigned a=0;a<(1u<<i);a++)leaves[a|(1u<<i)]=leaves[a]|(1u<<pos);
        }
        std::vector<Pair> h(4096);
        unsigned expand[4096]={};
        for(unsigned i=0;i<=all;++i){
            h[i]=items(leaves[i]);
            for(unsigned j=0;j<12;j++)if((i>>j)&1)expand[i]|=1u<<(2*j);
        }
        std::unordered_map<U,Best> states[2];
        unsigned seen=0;
        for(unsigned a=0;a<=all;a++){
            auto ab=all^a;
            for(unsigned b=ab;;b=(b-1)&ab){
                auto free=ab^b;
                for(unsigned c=free;;c=(c-1)&free){
                    ++seen;
                    if(h[a][1].n<=9 && h[b][1].n<=9 && h[c][1].n<=9){
                        unsigned q=small[a|b|c], u[3];
                        auto assignment=expand[a]+2*expand[b]+3*expand[c];
                        for(int j=0;j<3;j++)
                            u[j]=q-small[(a&label[j][0])|(b&label[j][1])|(c&label[j][2])];
                        for(unsigned m=0;m<8;m++){
                            const auto& x=h[a][m&1];const auto& y=h[b][(m>>1)&1];const auto& z=h[c][m>>2];
                            if(x.n>9||y.n>9||z.n>9)continue;
                            U key=sig(x,y,z);
                            // A triple of ordinary rules is also legal in OM.
                            auto& value=states[m!=0][key];
                            for(int j=0;j<3;j++)if(u[j]<=8){
                                auto& best=value.table[j][u[j]];
                                if((best>>27)<q)best=(q<<27)|(m<<24)|assignment;
                            }
                        }
                    }
                    if(!c)break;
                }
                if(!b)break;
            }
        }
        if(seen!=(1u<<24))return 3;
        for(int mixed=0;mixed<2;mixed++){
            std::map<U,Best> ordered(states[mixed].begin(),states[mixed].end());
            for(auto& p:ordered)for(unsigned k=0;k<3;k++)for(unsigned u=0;u<=8;u++){
                auto value=p.second.table[k][u];
                if(value)std::cout<<order<<' '<<p.first<<' '<<k<<' '<<u<<' '<<(value>>27)
                                  <<' '<<((value>>24)&7)<<' '<<(value&0xffffff)<<'\n';
            }
        }
        std::cerr<<"Order "<<order<<" assignments "<<seen<<" signatures "<<states[0].size()<<' '<<states[1].size()<<'\n';
    }
}
