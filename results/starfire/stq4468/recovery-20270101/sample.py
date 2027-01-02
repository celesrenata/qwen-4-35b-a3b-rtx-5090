from compileiq.ciq import Search
from compileiq.search_spaces.compilers import PtxasSearchSpace
from compileiq.utils.helpers import save_compiler_config
def blocked(*args,**kwargs): raise RuntimeError("no execution")
if __name__=="__main__":
    s=Search(objective_function=blocked,search_space=PtxasSearchSpace("13.5",tag="search-spaces-2026.11.10"),search_config={"generations":1,"pool_size":6})
    x=s.sample(1)[0]
    print(type(x),str(x)[:65])
    if isinstance(x,str): save_compiler_config("test.acf",x)
