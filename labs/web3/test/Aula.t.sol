// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;
import {Aula} from "../src/Aula.sol";

contract AulaTest {
    function testFuzzConservacao(uint64 a, uint64 b, uint64 valor) public pure {
        uint256 v = uint256(valor) % (uint256(a) + 1);
        (uint256 x, uint256 y) = Aula.transferir(a, b, v);
        assert(x + y == uint256(a) + b && x + v == a && y == uint256(b) + v);
    }

    function testFuzzCotas(uint64 d, uint64 s, uint64 t) public pure {
        uint256 ativos = uint256(t) + 1;
        uint256 c = Aula.cotas(d, s, ativos);
        uint256 produto = uint256(d) * s;
        assert(c * ativos <= produto && produto < (c + 1) * ativos);
    }

    function testFuzzLtv(uint64 n, uint64 g) public pure {
        uint256 garantia = uint256(g) + 1;
        uint256 p = Aula.ltvBps(n, garantia);
        uint256 valor = uint256(n) * 10000;
        assert(p * garantia <= valor && valor < (p + 1) * garantia);
    }
}
