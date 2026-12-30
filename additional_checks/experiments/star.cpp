// Enumerate the three-group star in S20. One fixed 12-owner order per input.
// This pass uses no DP over the tree. A 2-bit choice for each owner means
// 0 = deferred, 1,2,3 = admitted under labels 0,1,2. At positive acknowledgment
// cost, a deferred owner with all labels legal can always keep its old label.
#include <array>
#include <cstdint>
#include <algorithm>
#include <iostream>
#include <map>
#include <string>
#include <unordered_map>
#include <vector>

using key_t58=std::uint64_t;
using Subsets=std::array<unsigned,3>;
using Choices=std::array<std::array<std::array<unsigned,9>,2>,3>;
constexpr unsigned all=4095u;
constexpr int bits=12;
constexpr const char* before[]={"001122001122","012012012012","000112000112"};
static std::array<unsigned,65536> small;
static unsigned pop(unsigned a) {return small[a&65535]+small[a>>16];}
static key_t58 descriptors(const Subsets& c,const std::array<unsigned,4096>& ancestors) {
    // bit 0,1,2 of mask T indicate which groups need a particular item
    unsigned a=ancestors[c[0]],b=ancestors[c[1]],d=ancestors[c[2]];
    std::array<unsigned,7> z={a&~(b|d), b&~(a|d), a&b&~d, d&~(a|b), a&d&~b, b&d&~a, a&b&d};
    key_t58 sig=0;
    for(unsigned j=0;j<7;j++) sig|=key_t58(pop(z[j]))<<(5*j);
    return sig;
}
int main() {
    for(unsigned i=1;i<small.size();i++)small[i]=small[i/2]+(i&1u);
    std::array<Subsets,3> labels{};
    for(unsigned q=0;q<3;q++)for(unsigned i=0;i<bits;i++)
        labels[q][before[q][i]-'0']|=1u<<i;
    int index;
    while(std::cin>>index) {
        std::array<unsigned,4096> anc{};
        unsigned unique=0;
        for(unsigned i=0;i<bits;i++) {
            unsigned leaf;
            if(!(std::cin>>leaf)||leaf>=32||(unique&(1u<<leaf)))return 2;
            unique|=1u<<leaf;
            unsigned mask=0;
            for(unsigned p=(32+leaf)/2;p;p>>=1)mask|=1u<<p;
            for(unsigned v=0;v<(1u<<i);v++)anc[v+(1u<<i)]=anc[v]|mask;
        }
        std::unordered_map<key_t58,Choices> best;
        unsigned seen=0;
        // The key retains common demand counts. For the same signature, u
        // and layout, a plan with more admissions dominates at equal charge.
        for(unsigned a=0;a<=all;a++) {
            unsigned r1=all^a;
            for(unsigned b=r1;;b=(b-1)&r1) {
                unsigned r2=r1^b;
                for(unsigned c=r2;;c=(c-1)&r2) {
                    ++seen;
                    if(pop(anc[a])<=9&&pop(anc[b])<=9&&pop(anc[c])<=9) {
                        unsigned q=pop(a|b|c);
                        auto& t=best[descriptors({a,b,c},anc)];
                        for(int k=0;k<3;k++) {
                            auto const& y=labels[k];
                            unsigned u=q-pop((a&y[0])|(b&y[1])|(c&y[2]));
                            if(u<=8 && q>=(t[k][0][u])) {
                                if(q==t[k][0][u]&&q)continue;
                                unsigned pack=0;
                                for(unsigned j=0;j<bits;j++) {
                                    unsigned v=((a>>j)&1u)+2*((b>>j)&1u)+3*((c>>j)&1u);
                                    pack|=v<<(2*j);
                                }
                                t[k][0][u]=q;
                                t[k][1][u]=pack;
                            }
                        }
                    }
                    if(!c)break;
                }
                if(!b)break;
            }
        }
        if(seen!=(1u<<24))return 3;
        std::map<key_t58,Choices> sorted(best.begin(),best.end());
        for(auto const& pair:sorted)for(unsigned j=0;j<3;j++)for(unsigned u=0;u<=8;u++) {
            auto const& bymove=pair.second[j];
            if(bymove[0][u])std::cout<<index<<' '<<pair.first<<' '<<j<<' '<<u<<' '<<bymove[0][u]<<' '<<bymove[1][u]<<'\n';
        }
        std::cerr<<"order "<<index<<" visited "<<seen<<" choices, retained "<<best.size()<<" signatures\n";
    }
}
