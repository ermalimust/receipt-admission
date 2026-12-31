// Offline/online driver for the 32-request experiment (ID 41).
// The input supplies a family, the installed labels and all fixed positions.
// No precomputed scores, selections, helper placements or order are read.
#include <array>
#include <cstdint>
#include <algorithm>
#include <chrono>
#include <iostream>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>
namespace {
constexpr int H=9, U=8;
struct State { int i,j,q,moves,a,b,shared; unsigned p0,p1; };
using Set=std::vector<State>;
// S is ordinary with zero or one selected leaf. O requires >=2 owners
// at the root and transmits each selected leaf hash. M is mixed, A parity.
bool valid(char mode,int n) {return mode!='O'||n==2;}
int branch(char mode,int l,int r) {
    return (l||r) && ((mode=='M'||mode=='A')||!l||!r);
}
int intersection(char x,char y,const State& L,const State& R,bool leaves) {
    if(x=='A')return (L.i||R.i)&&(L.j||R.j);
    int count=(x=='M'&&y=='M'&&L.i&&L.j&&R.i&&R.j);
    // A cohort sends a missing child's hash or an owned leaf hash (O).
    auto common=[&](const State& v,const State& other) {
        return ((!v.i&&other.i)||(leaves&&x=='O'&&v.i)) &&
               ((!v.j&&other.j)||(leaves&&y=='O'&&v.j));
    };
    return count+common(L,R)+common(R,L);
}
bool order(const State& x,const State& y) {
    return std::tie(x.i,x.j,x.moves,x.a,x.b,y.shared,y.q,x.p0,x.p1) <
           std::tie(y.i,y.j,y.moves,y.a,y.b,x.shared,x.q,y.p0,y.p1);
}
Set prune(Set& v) {
    std::sort(v.begin(),v.end(),order);
    Set out;
    size_t start=0;
    for(const State& a:v) {
        if(out.empty()||out.back().i!=a.i||out.back().j!=a.j)start=out.size();
        bool skip=false;
        // Earlier rows within the same saturated occupancy use <= moves.
        for(size_t t=start;t<out.size();++t) {
            const State& b=out[t];
            if(b.q>=a.q && b.a<=a.a && b.b<=a.b && b.shared>=a.shared) {
                skip=true;break;
            }
        }
        if(!skip)out.push_back(a);
    }
    return out;
}
int pop(unsigned x) {int q=0;for(;x;x&=x-1)++q;return q;}
// One deterministic witness per retained state. Hash and parity types
// remain distinct. Empty and singleton cohorts use the "S" ordinary role.
// At N=32, A=135, B=236, one active group can serve at most eight (Section S7-D).
Set tree(const char* z,int n,int start,char x,char y) {
    if(n==1) {
        unsigned bit=1u<<start;
        return {{0,0,0,0,0,0,0,0,0},{1,0,1,*z-'0',x=='O',0,0,bit,0},
                {0,1,1,'1'-*z,0,y=='O',0,0,bit}};
    }
    auto L=tree(z,n/2,start,x,y),R=tree(z+n/2,n/2,start+n/2,x,y);
    Set v;
    for(const auto& l:L)for(const auto& r:R){
        int u=l.moves+r.moves;
        if(u>U)continue;
        int i=std::min(2,l.i+r.i),j=std::min(2,l.j+r.j);
        if((x=='S'&&i==2)||(y=='S'&&j==2))continue;
        int a=l.a+r.a+branch(x,l.i,r.i), b=l.b+r.b+branch(y,l.j,r.j);
        if(a>H||b>H)continue;
        int s=l.shared+r.shared+intersection(x,y,l,r,n==2);
        v.push_back({i,j,l.q+r.q,u,a,b,s,l.p0|r.p0,l.p1|r.p1});
    }
    return prune(v);
}
// The first eight registrations keep their original query order in the old tree.
std::array<int,3> oldCounts(const std::string& old,char x,char y) {
    std::array<int,2> active{};
    for(int i=0;i<8;++i)active[old[i]-'0']|=1<<i;
    std::array<uint32_t,2> codes{};
    for(int t=0;t<2;++t) {
        char mode=t?y:x;
        int mask=active[t];
        if(mode=='O' && (mask&(mask-1))) codes[t]|=uint32_t(mask)<<8;
        for(int n=8;n>=2;n/=2) {
            int parent=0;
            for(int i=0;i<n;i+=2) {
                int c=(mask>>i)&3;
                if(!c)continue;
                parent|=1<<(i/2);
                if(mode=='A'||(mode=='M'&&c==3))codes[t]|=1u<<(16+n/2+i/2);
                else if(c!=3)codes[t]|=1u<<(n+i+(c==1));
            }
            mask=parent;
        }
    }
    auto count=[](uint32_t a){int k=0;while(a){++k;a&=a-1;}return k;};
    return {count(codes[0]),count(codes[1]),count(codes[0]&codes[1])};
}

struct Packing {
    int cost=1000000, common=0, left=0, right=0, prefix=0;
};
Packing place(int a,int b,int s,int eta) {
    Packing best;
    for(int c=s;c>=0;--c)for(int l=0;l<=a-s;++l)for(int r=0;r<=b-s;++r) {
        const int prefix=std::min(135,236-6-eta-34*(c+l+r));
        if(prefix<1)continue;
        const int d=prefix<135?141-prefix:0;
        int t=eta+6+prefix+34*(c+l+r)+16;
        int x=a?34*(a-c-l)+d:0, y=b?34*(b-c-r)+d:0;
        if(std::max(x,y)>236)continue;
        t+=x+y+16*((x>0)+(y>0));
        if(t<best.cost) best=Packing{t,c,l,r,prefix};
    }
    return best;
}
std::ostream& operator<<(std::ostream& os,const Packing& p) {
    return os<<p.cost<<' '<<p.common<<' '<<p.left<<' '<<p.right<<' '<<p.prefix;
}
}
int main() {
    std::string f,z;
    std::array<int,32> pos{};
    if(!(std::cin>>f>>z)||z.size()!=32||z.find_first_not_of("01")!=std::string::npos)return 2;
    std::string leaf(32,'-');
    for(int i=0;i<32;++i) {
        if(!(std::cin>>pos[i])||pos[i]<0||pos[i]>=32||leaf[pos[i]]!='-')return 3;
        leaf[pos[i]]=z[i];
    }
    if(f!="O"&&f!="OM"&&f!="AP")return 4;
    auto begin=std::chrono::steady_clock::now();
    std::array<Packing,9> prev{};
    std::array<std::string,9> first;
    for(std::string mode:{"MM","MO","OM","OO","AA"}) {
        if((f=="O"&&mode!="OO")||((f=="AP")!=(mode=="AA")))continue;
        auto h=oldCounts(z,mode[0],mode[1]);
        for(int u=0;u<=8;++u) {
            auto a=place(h[0],h[1],h[2],u?std::min(68,61+u):0);
            if(a.cost<prev[u].cost) {prev[u]=a;first[u]=mode;}
        }
    }
    using Key=std::tuple<int,int,int,int,int,std::string,unsigned,unsigned>;
    Key best{1,0,0,0,0,"",0,0};
    std::string alphabet=f=="AP"?"A":(f=="OM"?"MOS":"OS");
    State win{};Packing next{};std::string second;
    for(char x:alphabet) for(char y:alphabet) {
        for(auto t:tree(leaf.data(),32,0,x,y)) {
            if(!valid(x,t.i)||!valid(y,t.j)||!t.i||!t.j||prev[t.moves].cost==1000000)continue;
            auto b=place(t.a,t.b,t.shared,0);
            if(b.cost==1000000)continue;
            std::string mode{x,y};
            Key k{-t.q,prev[t.moves].cost+b.cost+46*t.moves,t.moves,
                    (x=='O')+(y=='O'), std::max(pop(t.p0),pop(t.p1)),mode,t.p0,t.p1};
            if(k<best){best=k;win=t;next=b;second=mode;}
        }
    }
    if(win.q==0)return 5;
    auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-begin).count();
    std::cout<<win.q<<' '<<std::get<1>(best)<<' '<<win.moves<<' '<<win.p0<<' '<<win.p1<<' '
             <<first[win.moves]<<' '<<second<<' '<<prev[win.moves]<<' '<<next<<' '<<us<<'\n';
}
