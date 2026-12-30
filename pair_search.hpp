// n = ±2 mod 9 forces cube residues (eps,eps,0), so 3 cannot divide d.
// For fixed sign of x+y and d, exactly one z mod 3 can occur.
// The modulo-243 table can rule out the entire sign.
int screen_pair(U d,const Roots& roots){
 if(d%3==0)return 0;
 if(zmin<=U(cr) && d<=2*U(cr+1)){
   I top=I(std::min(zmax,U(cr)));
   for(I z=-top;z<=top;z++)
     if(U(std::abs(z))>=zmin && exact(d,z))return 1;
 }
 return pair_large(d,roots);
}
int pair_large(U d,const Roots& roots,PairTarget* masks=nullptr){
 if(!masks)masks=pair;
 U low=std::max({U(cr)+1,zmin,canonical_lower(d)});
 if(low>zmax)return 0;
 U rem=low%d,dm=d%81;
 for(int neg=0;neg<2;neg++){
   const auto& shifts=masks->skip[neg][dm];
   if(shifts[0]<0)continue;
   for(U root:roots){
     U r=neg&&root?d-root:root;
     U u=low+(r>=rem?r-rem:r+d-rem);
     if(u>zmax)continue;
     int k=shifts[u%3];
     if(k<0)continue;
     UW first=UW(u)+UW(k)*d;
     if(first>zmax)continue;
     u=U(first);
     for(;;){
       U left=zmax-u;
       bool more=left/192>=d;
       U live=more?~U(0):~U(0)>>(63-(left/d)/3);
       U bits=masks->word(neg,d,u,live);
       while(bits){
         U i=__builtin_ctzll(bits);
         U v=u+(3*i)*d; // live guarantees v <= zmax <= INT64_MAX
         ++positions;
         if(exact(d,neg?-I(v):I(v)))return 1;
         bits&=bits-1;
       }
       if(!more)break;
       u+=192*d;
       if((++ticks&4095)==0&&cancelled())return 2;
     }
   }
 }
 return 0;
}
