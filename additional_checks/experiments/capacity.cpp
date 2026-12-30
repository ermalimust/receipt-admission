// Exact maximum service in the three-frame format. Inputs are public label layouts.
// Build with c++ -O3 -std=c++17 capacity.cpp -o capacity
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

namespace {
constexpr int H = 22;  // floor((2*450-135-6)/34), over all tested bodies
constexpr int U = 8;
constexpr int D = H + 1;
constexpr int K = D * D * D;
constexpr int profiles = 8;
using Scores = std::array<int,profiles*2>;
using Answer = std::array<Scores,3>;
constexpr int limits[] = {201,217,235,450};
int context(int p) {return p < 4 ? 135 : 215;}
int body(int p) {return limits[p % 4];}
struct State {
    int i, j, q, moves, a, b, shared;
};
using Set = std::vector<State>;
int code(int a,int b,int s) {return (a*D+b)*D+s;}
bool fit(int A,int B,int notice,int a,int b,int s) {
    // At fixed number of shared-frame entries, giving the common entries
    // priority can only relax the two private-frame constraints.
    for (int k=0; k<=std::min(a+b-s,(B-7-notice)/34); ++k) {
        int x=std::min(A,B-6-notice-34*k);
        if(x<1)continue;
        int left=B-(x<A?A-x+6:0);
        if(left<0)continue;
        int r=left/34, c=std::min(k,s);
        int lo=std::max({0,a-c-r,k-c-(b-s)});
        int hi=std::min({a-s,k-c,k-c-std::max(0,b-c-r)});
        if(lo<=hi)return true;
    }
    return false;
}
std::array<int,K> possible{};
void init() {
    for(int a=0;a<=H;++a)for(int b=0;b<=H;++b)
    for(int s=0;s<=std::min(a,b);++s)for(int p=0;p<profiles;++p)
        if(fit(context(p),body(p),0,a,b,s)) possible[code(a,b,s)]|=1<<p;
}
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
    return std::tie(x.i,x.j,x.moves,x.a,x.b,y.shared,y.q) <
           std::tie(y.i,y.j,y.moves,y.a,y.b,x.shared,x.q);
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
// Reuse subtrees through height three. Tree labels distinguish empty leaves.
struct Table {
    char x,y;
    std::vector<Set> cache;
    Table(char l,char r): x(l), y(r), cache(13122) {}
    Set tree(const char* z,int n,int height) {
        int key=0;
        if(n<=8) {
            key=1;
            for(int i=0;i<n;++i)key=3*key+(z[i]=='-'?0:1+z[i]-'0');
            if(!cache[key].empty())return cache[key];
        }
        Set v;
        if(n==1) {
            v.push_back({0,0,0,0,0,0,0});
            if(*z!='-') {
                v.push_back({1,0,1,*z-'0',x=='O',0,0});
                v.push_back({0,1,1,'1'-*z,0,y=='O',0});
            }
        } else {
            auto left=tree(z,n/2,height-1), right=tree(z+n/2,n/2,height-1);
            for(const auto& l:left)for(const auto& r:right) {
                int u=l.moves+r.moves;
                if(u>U)continue;
                int i=std::min(2,l.i+r.i), j=std::min(2,l.j+r.j);
                if((x=='S'&&i==2)||(y=='S'&&j==2))continue;
                int a=l.a+r.a+branch(x,l.i,r.i), b=l.b+r.b+branch(y,l.j,r.j);
                if(std::max(a,b)>H-(5-height))continue;
                int s=l.shared+r.shared+intersection(x,y,l,r,n==2);
                v.push_back({i,j,l.q+r.q,u,a,b,s});
            }
            v=prune(v);
        }
        if(key)cache[key]=v;
        return v;
    }
    // At the root only capacity, moves and service affect the objective.
    void join(const std::string& z,std::vector<int>& best,std::vector<int>& touched) {
        auto left=tree(z.data(),16,4), right=tree(z.data()+16,16,4);
        for(const auto& l:left)for(const auto& r:right) {
            int u=l.moves+r.moves;
            if(u>U)continue;
            int i=std::min(2,l.i+r.i), j=std::min(2,l.j+r.j);
            if((x=='S'&&i==2)||(y=='S'&&j==2)||!valid(x,i)||!valid(y,j))continue;
            int a=l.a+r.a+branch(x,l.i,r.i), b=l.b+r.b+branch(y,l.j,r.j);
            if(std::max(a,b)>H)continue;
            int s=l.shared+r.shared+intersection(x,y,l,r,false);
            int idx=code(a,b,s)+u*K;
            if(best[idx]<0)touched.push_back(idx);
            best[idx]=std::max(best[idx],l.q+r.q);
        }
    }
};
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
Answer solve(int m,const std::string& old,const std::string& z) {
    static std::vector<Table> tables;
    if(tables.empty()) {
        for(char x:std::string("OSM"))for(char y:std::string("OSM"))tables.emplace_back(x,y);
        tables.emplace_back('A','A');
    }
    int allowed[3][U+1]{};
    for(std::string modes:{"OO","OM","MO","MM","AA"}) {
        int family=modes=="OO"?0:modes=="AA"?2:1;
        auto v=oldCounts(old,modes[0],modes[1]);
        for(int u=0;u<=U;++u) {
            int notice=u?std::min(60+2*((m+7)/8),61+u):0;
            for(int p=0;p<profiles;++p)
                if(fit(context(p),body(p),notice,v[0],v[1],v[2]))
                    allowed[family][u]|=1<<p;
        }
    }
    for(int u=0;u<=U;++u)allowed[1][u]|=allowed[0][u];
    Answer ans;
    for(int f=0;f<3;++f)for(int p=0;p<profiles;++p)
        ans[f][2*p]=ans[f][2*p+1]=(allowed[f][0]&(1<<p))?0:-1;
    static std::vector<int> best((U+1)*K,-1);
    std::vector<int> touched;
    for(int family=0;family<3;++family) {
        for(auto& t:tables) {
            int type=t.x=='A'?2:(t.x=='M'||t.y=='M')?1:0;
            if(type==family)t.join(z,best,touched);
        }
        for(int idx:touched) {
            int u=idx/K,q=best[idx];best[idx]=-1;
            for(int f=family;f<=(family==0?1:family);++f) {
                int bits=possible[idx%K]&allowed[f][u];
                for(int p=0;bits;++p,bits>>=1)if(bits&1) {
                    if(!u)ans[f][2*p]=std::max(ans[f][2*p],q);
                    ans[f][2*p+1]=std::max(ans[f][2*p+1],q);
                }
            }
        }
        touched.clear();
    }
    return ans;
}
}
int main() {
    init();
    int m;
    std::string old,z;
    while(std::cin>>m>>old>>z) {
        if((m!=16&&m!=32)||z.size()!=32||old.size()!=8||
           z.find_first_not_of("01-")!=std::string::npos||
           old.find_first_not_of("01")!=std::string::npos||
           std::count(z.begin(),z.end(),'-')!=32-m) return 2;
        auto answer=solve(m,old,z);
        for(auto& row:answer)for(auto q:row)std::cout<<q<<' ';
        std::cout<<'\n'<<std::flush;
    }
    return 0;
}
