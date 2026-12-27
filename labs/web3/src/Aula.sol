// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

library Aula {
    function transferir(uint256 saldo, uint256 destino, uint256 valor) internal pure returns (uint256, uint256) {
        return (saldo - valor, destino + valor);
    }

    function cotas(uint256 deposito, uint256 oferta, uint256 ativos) internal pure returns (uint256) {
        return deposito * oferta / ativos;
    }

    function ltvBps(uint256 divida, uint256 garantia) internal pure returns (uint256) {
        return divida * 10000 / garantia;
    }
}
